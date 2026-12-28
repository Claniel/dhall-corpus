#!/usr/bin/env python3
"""Compare two result files written by run.py.

Exits with 1 when a file has a different status or a different output. Files
that fail both times with another message are counted, but they are not a
difference unless --messages is given.
"""
import argparse
import difflib
import json
import re
import sys

CONTROL = re.compile(r"\x1b\[[0-9;]*m|[\x00-\x08\x0b-\x1f\x7f]")


def load(path):
    with open(path, encoding="utf-8") as lines:
        return {result["file"]: result for result in map(json.loads, lines)}


def show(old, new, key, limit):
    diff = difflib.unified_diff(old[key].splitlines(), new[key].splitlines(),
                                "old", "new", n=1, lineterm="")
    for number, line in enumerate(diff):
        if number == limit:
            print("    ...")
            break
        print("    " + CONTROL.sub("", line)[:200])


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("old")
    parser.add_argument("new")
    parser.add_argument("--messages", action="store_true",
                        help="also report error messages that changed")
    parser.add_argument("--lines", type=int, default=12,
                        help="most lines of a difference to print (default: 12)")
    args = parser.parse_args()

    old, new = load(args.old), load(args.new)
    if old.keys() != new.keys():
        print(f"{len(old.keys() ^ new.keys())} files are only in one of the two results")
    both = sorted(old.keys() & new.keys())
    same = messages = different = 0
    for name in both:
        a, b = old[name], new[name]
        if a["status"] != b["status"]:
            different += 1
            print(f"{name}: {a['status']} -> {b['status']}")
            show(a, b, "stderr", args.lines)
        elif a["stdout"] != b["stdout"]:
            different += 1
            print(f"{name}: output changed")
            show(a, b, "stdout", args.lines)
        elif a["stderr"] != b["stderr"]:
            messages += 1
            if args.messages:
                print(f"{name}: message changed")
                show(a, b, "stderr", args.lines)
        else:
            same += 1
    print(f"{len(both)} files: {same} same, {different} different, "
          f"{messages} with another message")
    return 1 if different or (args.messages and messages) else 0


if __name__ == "__main__":
    sys.exit(main())
