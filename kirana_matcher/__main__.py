"""Command line: python -m kirana_matcher <store_a.csv> <store_b.csv> <output_dir>"""

import argparse
import sys
from collections import Counter

from .matcher import run


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="python -m kirana_matcher",
        description="Match store A listings to the same product in store B.",
    )
    parser.add_argument("store_a", help="store A CSV (a_id, brand, name, size, price)")
    parser.add_argument("store_b", help="store B CSV (b_id, title, price, availability)")
    parser.add_argument("output_dir", help="folder to write matches.csv and reasons.csv")
    args = parser.parse_args(argv)

    try:
        results = run(args.store_a, args.store_b, args.output_dir)
    except OSError as e:
        print(f"error: {e}", file=sys.stderr)
        return 1

    counts = Counter(r.status for r in results)
    summary = ", ".join(f"{k} {counts[k]}" for k in ("MATCH", "REVIEW", "NO_MATCH"))
    print(f"{len(results)} listings: {summary}. Wrote {args.output_dir}/matches.csv and reasons.csv")
    return 0


if __name__ == "__main__":
    sys.exit(main())
