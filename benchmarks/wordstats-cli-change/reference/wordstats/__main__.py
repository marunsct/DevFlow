import argparse
import json
import re
import sys
from collections import Counter

WORD = re.compile(r"[A-Za-z0-9']+")


def main(argv=None):
    parser = argparse.ArgumentParser(prog="wordstats")
    parser.add_argument("file")
    parser.add_argument("--top", type=int)
    parser.add_argument("--json", action="store_true")
    parser.add_argument("--unique", action="store_true")
    parser.add_argument("--min-length", type=int, default=0)
    args = parser.parse_args(argv)
    if args.top is not None and args.top < 1:
        print("wordstats: --top must be at least 1", file=sys.stderr)
        return 2
    try:
        text = sys.stdin.read() if args.file == "-" else open(args.file, encoding="utf-8").read()
    except OSError as error:
        print(f"wordstats: {error}", file=sys.stderr)
        return 2
    words = WORD.findall(text)
    if args.unique:
        unique = len({word.lower() for word in words})
        print(json.dumps({"unique": unique}) if args.json else f"unique: {unique}")
        return 0
    if args.top is not None:
        counts = Counter(word.lower() for word in words if len(word) >= args.min_length)
        top = sorted(counts.items(), key=lambda item: (-item[1], item[0]))[: args.top]
        if args.json:
            print(json.dumps({"top": [{"word": w, "count": c} for w, c in top]}))
        else:
            for word, count in top:
                print(f"{word} {count}")
        return 0
    stats = {"words": len(words), "lines": len(text.splitlines()), "characters": len(text)}
    if args.json:
        print(json.dumps(stats))
    else:
        for key, value in stats.items():
            print(f"{key}: {value}")
    return 0


sys.exit(main())
