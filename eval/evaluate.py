"""Compare a matches.csv with a hand-made answer key.

    python eval/evaluate.py [matches.csv] [golden.csv]

Defaults: output/matches.csv and eval/golden.csv. Only this script reads the
answer key; the matcher never does.

Exit code 1 if there is any wrong match (the costly mistake), else 0.
"""

from __future__ import annotations

import argparse
import csv
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
COLUMNS = ("a_id", "b_id", "status", "cheaper")


def load(path: Path) -> tuple[dict[str, dict[str, str]], list[str]]:
    """Rows by a_id, with spaces stripped from every value; plus duplicate ids."""
    rows: dict[str, dict[str, str]] = {}
    duplicates: list[str] = []
    with open(path, newline="", encoding="utf-8-sig") as f:
        for raw in csv.DictReader(f):
            row = {(k or "").strip(): (v or "").strip() for k, v in raw.items()}
            row = {c: row.get(c, "") for c in COLUMNS}
            if row["a_id"] in rows:
                duplicates.append(row["a_id"])
            rows[row["a_id"]] = row
    return rows, duplicates


def show(pred: dict[str, str] | None, gold: dict[str, str] | None) -> str:
    def part(r):
        if r is None:
            return "(missing)"
        return f"{r['status']:<8} b={r['b_id'] or '-':<6} cheaper={r['cheaper'] or '-'}"

    a_id = (pred or gold)["a_id"]
    return f"  {a_id:<8} got: {part(pred)}   expected: {part(gold)}"


def section(title: str, lines: list[str]) -> None:
    print(f"\n{title}: {len(lines)}")
    for line in lines:
        print(line)


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    p.add_argument("matches", nargs="?", default=ROOT / "output" / "matches.csv", type=Path)
    p.add_argument("golden", nargs="?", default=ROOT / "eval" / "golden.csv", type=Path)
    args = p.parse_args(argv)

    try:
        pred, pred_dups = load(args.matches)
        gold, gold_dups = load(args.golden)
    except OSError as e:
        print(f"error: {e}", file=sys.stderr)
        return 2

    ids = list(gold) + [a for a in pred if a not in gold]
    wrong, missed, review, bad_cheaper, absent = [], [], [], [], []

    for a_id in ids:
        g, r = gold.get(a_id), pred.get(a_id)
        if g is None or r is None:
            absent.append(show(r, g))
            continue
        gold_match = g["status"] == "MATCH"
        if r["status"] == "MATCH":
            # A match the key doesn't agree with: a different B, or no match at all.
            if not gold_match or r["b_id"] != g["b_id"]:
                wrong.append(show(r, g))
            elif r["cheaper"] != g["cheaper"]:
                bad_cheaper.append(show(r, g))
        elif gold_match:
            missed.append(show(r, g))
        if r["status"] == "REVIEW":
            review.append(show(r, g))

    gold_matches = sum(g["status"] == "MATCH" for g in gold.values())
    pred_matches = sum(r["status"] == "MATCH" for r in pred.values())
    right = sum(
        1 for a, r in pred.items()
        if r["status"] == "MATCH" and a in gold
        and gold[a]["status"] == "MATCH" and gold[a]["b_id"] == r["b_id"]
    )

    print(f"matches: {args.matches}")
    print(f"golden:  {args.golden}")
    print(f"\nrows: {len(pred)} in matches, {len(gold)} in golden")
    print(f"MATCH: {pred_matches} given, {right} right, {gold_matches} in golden")

    section("WRONG MATCHES (most important)", wrong)
    section("Missed matches (golden says MATCH, we did not)", missed)
    section("REVIEW rows", review)
    section("Wrong cheaper (right match, wrong A/B/SAME)", bad_cheaper)
    if absent:
        section("Rows in only one file", absent)
    if pred_dups or gold_dups:
        print(f"\nduplicate a_id: matches {pred_dups}, golden {gold_dups}")

    return 1 if wrong else 0


if __name__ == "__main__":
    sys.exit(main())
