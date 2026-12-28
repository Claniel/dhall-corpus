# Dhall corpus

A list of 296 public repositories with [Dhall](https://dhall-lang.org) files, and scripts that run `dhall` on those files and compare two versions of it. It is meant for people who work on a Dhall implementation and want to see what a change does to real files.

The list gives 8,353 different files: 1,845 from `dhall-lang/dhall-lang`, mostly its tests, and 6,508 from other projects.

The files themselves are not in this repository, because they belong to their authors. `fetch.py` downloads them from GitHub at the commits in [repos.tsv](repos.tsv), so everybody gets the same files.

## Download the files

You need Python 3.10 or newer, without any packages.

```
python3 fetch.py
```

This takes about a minute and needs about 420 MB in the folder `corpus`. The files to test are listed in `corpus/files.txt`. Duplicates and files over 300 kB are left out, and so is everything above 250 files from one repository, except for `dhall-lang/dhall-lang`. With `--limit 0` you get all 15,688 files.

## Run dhall on them

These are files from strangers, and Dhall can read local files and open URLs. Run them in a container without network:

```
docker run --rm --network none --dns 127.0.0.1 --dns-opt timeout:1 --dns-opt attempts:1 \
  -v "$PWD:/work" -w /work python:3.13-slim \
  python3 run.py ./dhall-old results/old.jsonl
```

`./dhall-old` is the `dhall` program to run, for example from a [release](https://github.com/dhall-lang/dhall-haskell/releases) or your own build. It has to be inside this folder, and it has to run in the container. The `--dns` options only save time: a statically linked `dhall`, such as 1.42.0, otherwise waits five seconds for every host name.

Useful options of `run.py`:

| Option | Meaning |
| --- | --- |
| `--command NAME` | `normalize` (default), `type`, `hash`, `resolve`, `format` or `lint` |
| `--only TEXT` | only files with this text in their path |
| `--jobs N` | how many files at the same time |
| `--timeout N` | seconds for one file, 20 by default |

At the end it prints how many files were `ok`, gave an `error`, made `dhall` crash (`crash`) or took too long (`timeout`). Errors are normal: some tests of `dhall-lang` have to fail, some files are old, and without network every file with a remote import fails.

## Compare two versions

```
python3 compare.py results/old.jsonl results/new.jsonl
```

It prints every file whose status or output changed. Between 1.42.0 and 1.42.2 that is:

```
8353 files: 8308 same, 6 different, 39 with another message
```

All six are tests of `dhall-lang` for `with` on `Optional` values and for binary literals. Add `--messages` to see the error messages that changed too.

## Results of 1.42.2

Without network, on the 8,353 files:

| Command | ok | error | crash | timeout |
| --- | --- | --- | --- | --- |
| `normalize`, `type`, `hash` | 5,426 | 2,927 | 0 | 0 |
| `resolve` | 5,710 | 2,643 | 0 | 0 |
| `format`, `lint` | 8,203 | 150 | 0 | 0 |

## Files with remote imports

About 2,300 files import something from a URL and stop there without network. To run them, leave out `--network none` and the `--dns` options and add `--cache cache`, which keeps imports that have an integrity check. One file can need hundreds of requests, so please do this for a part of the files, with `--only`.

## Changing the list

To add a repository, add a line to `repos.tsv` with its name, a full commit hash and the licence, separated by tabs. The licence is what GitHub detects; `none` means that it found no licence file, so do not republish those files.

If you want your repository removed from the list, open an issue.

## Licence

The scripts and the list are under the [MIT licence](LICENSE). The downloaded files keep the licence of their authors.
