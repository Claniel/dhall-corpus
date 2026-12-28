#!/usr/bin/env python3
"""Run one dhall command on every file of the corpus and save the results.

The result file has one JSON object per line: file, status, stdout, stderr.
The status is "ok", "error" (dhall reported an error), "crash" or "timeout".
"""
import argparse
import collections
import concurrent.futures
import json
import os
import pathlib
import subprocess
import sys
import tempfile

HERE = pathlib.Path(__file__).resolve().parent

# format and lint read standard input, because they would rewrite a named file.
COMMANDS = {
    "normalize": ["--file"],
    "type": ["type", "--file"],
    "hash": ["hash", "--file"],
    "resolve": ["resolve", "--file"],
    "format": ["format"],
    "lint": ["lint"],
}


def run(dhall, command, corpus, name, timeout, cache):
    with tempfile.TemporaryDirectory() as empty:
        # Only these variables are set, so that the results do not depend on
        # the machine and a Dhall file cannot read your environment.
        env = {
            "PATH": "/usr/bin:/bin",
            "LC_ALL": "C.UTF-8",
            "HOME": "/nonexistent",
            "XDG_CACHE_HOME": str(cache or empty),
        }
        arguments = [str(dhall), "--plain", *COMMANDS[command]]
        if arguments[-1] == "--file":
            arguments.append(name)
            source = subprocess.DEVNULL
        else:
            source = open(corpus / name, "rb")
        try:
            done = subprocess.run(arguments, cwd=corpus, env=env, stdin=source,
                                  capture_output=True, timeout=timeout)
        except subprocess.TimeoutExpired:
            return {"file": name, "status": "timeout", "stdout": "", "stderr": ""}
        finally:
            if source is not subprocess.DEVNULL:
                source.close()
    if done.returncode == 0:
        status = "ok"
    elif done.returncode < 0 or done.returncode > 128:
        status = "crash"
    else:
        status = "error"
    return {
        "file": name,
        "status": status,
        "stdout": done.stdout.decode("utf-8", "replace"),
        "stderr": done.stderr.decode("utf-8", "replace"),
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("dhall", type=pathlib.Path, help="the dhall program to run")
    parser.add_argument("results", type=pathlib.Path, help="where to save the results")
    parser.add_argument("--command", choices=COMMANDS, default="normalize")
    parser.add_argument("--corpus", type=pathlib.Path, default=HERE / "corpus")
    parser.add_argument("--jobs", type=int, default=max(1, (os.cpu_count() or 2) // 2))
    parser.add_argument("--timeout", type=float, default=20, help="seconds for one file")
    parser.add_argument("--only", default="", metavar="TEXT",
                        help="only files with this text in their path")
    parser.add_argument("--cache", type=pathlib.Path, metavar="FOLDER",
                        help="share one import cache between all files")
    args = parser.parse_args()

    dhall = args.dhall.resolve()
    if not os.access(dhall, os.X_OK):
        parser.error(f"cannot run {dhall}")
    cache = args.cache and args.cache.resolve()
    if cache:
        cache.mkdir(parents=True, exist_ok=True)
    corpus = args.corpus.resolve()
    names = (corpus / "files.txt").read_text(encoding="utf-8").splitlines()
    names = [name for name in names if args.only in name]

    args.results.parent.mkdir(parents=True, exist_ok=True)
    total = collections.Counter()
    with concurrent.futures.ThreadPoolExecutor(args.jobs) as pool, \
            open(args.results, "w", encoding="utf-8") as output:
        results = pool.map(lambda name: run(dhall, args.command, corpus, name,
                                            args.timeout, cache), names)
        for count, result in enumerate(results, 1):
            output.write(json.dumps(result) + "\n")
            total[result["status"]] += 1
            if result["status"] in ("crash", "timeout"):
                print(f"{result['status']}: {result['file']}")
            if count % 1000 == 0:
                print(f"{count} of {len(names)} files")
    print(", ".join(f"{total[s]} {s}" for s in ("ok", "error", "crash", "timeout")))
    return 0


if __name__ == "__main__":
    sys.exit(main())
