#!/usr/bin/env python3
"""Download the repositories listed in repos.tsv and pick the Dhall files to test.

Every repository is downloaded from GitHub at the commit given in the list, so
two people who run this script get the same files. Only the standard library
is used.
"""
import argparse
import concurrent.futures
import hashlib
import io
import pathlib
import sys
import tarfile
import time
import urllib.request

HERE = pathlib.Path(__file__).resolve().parent
MAX_FILE = 1_000_000  # bytes, larger files are not unpacked
MAX_DHALL = 300_000  # bytes, larger Dhall files are not tested


def read_list(path):
    lines = path.read_text(encoding="utf-8").splitlines()[1:]
    return [line.split("\t")[:2] for line in lines if line.strip()]


def download(url, tries=4):
    for attempt in range(1, tries + 1):
        try:
            with urllib.request.urlopen(url, timeout=60) as answer:
                return answer.read()
        except OSError:
            if attempt == tries:
                raise
            time.sleep(3 * attempt)


def unpack(data, target):
    """Write the regular files of a tarball below target, without its top folder.

    Links are skipped, and so is any name that would leave the target folder.
    """
    with tarfile.open(fileobj=io.BytesIO(data), mode="r:gz") as tar:
        for member in tar:
            parts = pathlib.PurePosixPath(member.name).parts[1:]
            if not member.isfile() or member.size > MAX_FILE:
                continue
            if not parts or ".." in parts or ".git" in parts:
                continue
            path = target.joinpath(*parts)
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(tar.extractfile(member).read())


def fetch(repository, commit, out):
    target = out / repository.replace("/", "__")
    done = target / ".fetched"
    if done.is_file() and done.read_text() == commit:
        return
    data = download(f"https://codeload.github.com/{repository}/tar.gz/{commit}")
    unpack(data, target)
    target.mkdir(parents=True, exist_ok=True)
    done.write_text(commit)


def pick(repositories, out, limit):
    """Choose the files: no duplicates, and not too many from one repository."""
    seen, chosen = set(), []
    for repository, _ in repositories:
        folder = out / repository.replace("/", "__")
        found = []
        for path in folder.rglob("*.dhall"):
            if path.is_file():
                name = path.relative_to(out).as_posix()
                found.append((hashlib.sha256(name.encode()).digest(), name, path))
        taken = 0
        # The order is by hash, so the limit takes an even sample of the folders.
        for _, name, path in sorted(found):
            if limit and taken == limit and repository != "dhall-lang/dhall-lang":
                break
            data = path.read_bytes()
            digest = hashlib.sha256(data).digest()
            if len(data) > MAX_DHALL or b"\0" in data or digest in seen:
                continue
            seen.add(digest)
            chosen.append(name)
            taken += 1
    return sorted(chosen)


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--out", type=pathlib.Path, default=HERE / "corpus")
    parser.add_argument("--jobs", type=int, default=8, help="downloads at the same time")
    parser.add_argument("--limit", type=int, default=250,
                        help="most files from one repository, 0 for all (default: 250)")
    args = parser.parse_args()

    repositories = read_list(HERE / "repos.tsv")
    args.out.mkdir(parents=True, exist_ok=True)
    failed = []
    with concurrent.futures.ThreadPoolExecutor(args.jobs) as pool:
        jobs = {pool.submit(fetch, name, commit, args.out): name
                for name, commit in repositories}
        for count, job in enumerate(concurrent.futures.as_completed(jobs), 1):
            if job.exception():
                failed.append(jobs[job])
                print(f"{jobs[job]}: {job.exception()}", file=sys.stderr)
            if count % 50 == 0 or count == len(jobs):
                print(f"{count} of {len(jobs)} repositories")

    files = pick(repositories, args.out, args.limit)
    (args.out / "files.txt").write_text("".join(f + "\n" for f in files), encoding="utf-8")
    print(f"{len(files)} Dhall files, listed in {args.out / 'files.txt'}")
    if failed:
        print(f"{len(failed)} repositories could not be downloaded: {', '.join(sorted(failed))}")
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
