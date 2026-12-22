"""Decide, for every store A listing, which store B listing is the same product.

A wrong match is much worse than no match, so a MATCH needs exactly one
clean candidate: brand and name words all found, the same size, unit and
pack count, and no unexplained words in the B title. Anything that is
close but not certain becomes REVIEW.
"""

from __future__ import annotations

import csv
from collections import Counter
from dataclasses import dataclass, field
from decimal import Decimal
from pathlib import Path

from .parsing import Size, describe_size, is_in_stock, parse_price, parse_size
from .words import match_words, words

MATCH, NO_MATCH, REVIEW = "MATCH", "NO_MATCH", "REVIEW"

# Candidate verdicts, best first.
CLEAN = "clean"
EXTRA_WORDS = "extra_words"
SIZE_UNREADABLE = "size_unreadable"
PARTIAL_BRAND = "partial_brand"  # only some brand words in the title
REJECTED = "rejected"


@dataclass
class ListingA:
    a_id: str
    brand: str
    name: str
    size_text: str
    brand_words: list[str]
    name_words: list[str]
    size: Size | None
    price: Decimal | None

    @property
    def text(self) -> str:
        return " | ".join(p for p in (self.brand, self.name, self.size_text) if p)


@dataclass
class ListingB:
    b_id: str
    title: str
    words: list[str]
    size: Size | None
    price: Decimal | None
    in_stock: bool


@dataclass
class Candidate:
    b: ListingB
    verdict: str
    reason: str


@dataclass
class Result:
    a: ListingA
    status: str
    b: ListingB | None = None  # set only for MATCH
    cheaper: str = ""
    decision: str = ""
    candidates: list[Candidate] = field(default_factory=list)


# --- Reading -----------------------------------------------------------------


def read_rows(path: str | Path) -> list[dict[str, str]]:
    """Read a CSV into dicts of stripped strings. An empty file gives []."""
    with open(path, newline="", encoding="utf-8-sig") as f:
        reader = csv.DictReader(f)
        rows = []
        for row in reader:
            rows.append(
                {
                    (k or "").strip(): (v or "").strip()
                    for k, v in row.items()
                    if isinstance(v, str) or v is None
                }
            )
        return rows


def make_a(row: dict[str, str]) -> ListingA:
    brand, name, size_text = row.get("brand", ""), row.get("name", ""), row.get("size", "")
    brand_words = words(brand)
    # A name word that repeats a brand word ("Dairy" in brand and name) only
    # needs to appear once in the B title.
    name_words = [w for w in words(name) if w not in brand_words]
    # The size usually sits in the size column, but a pack count may be in
    # the name ("Soap (Pack of 3)"), so read both together.
    size = parse_size(f"{name} {size_text}")
    return ListingA(
        a_id=row.get("a_id", ""),
        brand=brand,
        name=name,
        size_text=size_text,
        brand_words=brand_words,
        name_words=name_words,
        size=size,
        price=parse_price(row.get("price")),
    )


def make_b(row: dict[str, str]) -> ListingB:
    title = row.get("title", "")
    return ListingB(
        b_id=row.get("b_id", ""),
        title=title,
        words=words(title),
        size=parse_size(title),
        price=parse_price(row.get("price")),
        in_stock=is_in_stock(row.get("availability")),
    )


# --- Comparing one A listing with one B listing ------------------------------


def compare(a: ListingA, b: ListingB) -> Candidate | None:
    """Judge one pair. None means "not related at all", so not worth listing."""
    brand = match_words(a.brand_words, b.words, fuzzy=False)
    name = match_words(a.name_words, brand.remaining, fuzzy=True)
    brand_ok = bool(a.brand_words) and not brand.unmatched
    name_ok = bool(a.name_words) and not name.unmatched
    notes = brand.notes + name.notes
    how = f"; read {', '.join(notes)}" if notes else ""

    if not brand_ok and not name_ok:
        return None
    partial_brand = len(brand.unmatched) < len(a.brand_words)
    if not brand_ok and name_ok and partial_brand and a.size and a.size == b.size:
        # e.g. A "Bumble Bay", B "Bumble Gold": maybe the brand written short,
        # maybe a sister brand. Name and size agree exactly, so a person decides.
        return Candidate(
            b, PARTIAL_BRAND,
            f"name and size match, but brand words not in title: {' '.join(brand.unmatched)}{how}",
        )
    if not brand_ok:
        missing = brand.unmatched or ["(A has no brand)"]
        return Candidate(b, REJECTED, f"brand words not in title: {' '.join(missing)}")
    if not name_ok:
        missing = name.unmatched or ["(A has no name)"]
        return Candidate(b, REJECTED, f"name words not in title: {' '.join(missing)}")
    if a.size is None or b.size is None:
        side = "A size" if a.size is None else "B size"
        return Candidate(b, SIZE_UNREADABLE, f"brand and name match, {side} unreadable{how}")
    if a.size != b.size:
        return Candidate(
            b, REJECTED, f"size differs: A {describe_size(a.size)}, B {describe_size(b.size)}"
        )
    if name.remaining:
        return Candidate(b, EXTRA_WORDS, f"extra words in title: {' '.join(name.remaining)}{how}")
    return Candidate(b, CLEAN, f"brand, name and size match{how}")


# --- Deciding ----------------------------------------------------------------

_ORDER = {CLEAN: 0, EXTRA_WORDS: 1, SIZE_UNREADABLE: 2, PARTIAL_BRAND: 3, REJECTED: 4}


def decide(a: ListingA, bs: list[ListingB]) -> Result:
    candidates = [c for c in (compare(a, b) for b in bs) if c is not None]
    candidates.sort(key=lambda c: _ORDER[c.verdict])
    clean = [c for c in candidates if c.verdict == CLEAN]
    unsure = [c for c in candidates if c.verdict in (EXTRA_WORDS, SIZE_UNREADABLE, PARTIAL_BRAND)]

    if len(clean) == 1:
        return Result(a, MATCH, clean[0].b, decision="one clean candidate", candidates=candidates)
    if len(clean) > 1:
        ids = ", ".join(c.b.b_id for c in clean)
        return Result(a, REVIEW, decision=f"several clean candidates: {ids}", candidates=candidates)
    if unsure:
        ids = ", ".join(c.b.b_id for c in unsure)
        return Result(a, REVIEW, decision=f"no clean candidate; close: {ids}", candidates=candidates)
    return Result(a, NO_MATCH, decision="no candidate passed", candidates=candidates)


def cheaper(a: ListingA, b: ListingB) -> str:
    if not b.in_stock or a.price is None or b.price is None:
        return ""
    if a.price < b.price:
        return "A"
    if b.price < a.price:
        return "B"
    return "SAME"


def match_all(a_rows: list[dict[str, str]], b_rows: list[dict[str, str]]) -> list[Result]:
    a_list = [make_a(r) for r in a_rows]
    b_list = [make_b(r) for r in b_rows]
    results = [decide(a, b_list) for a in a_list]

    # One B listing can be the same product as at most one A listing. If two
    # A rows both claim it, we can't tell which is right, so both go to REVIEW.
    claims = Counter(id(r.b) for r in results if r.status == MATCH)
    for r in results:
        if r.status == MATCH and claims[id(r.b)] > 1:
            r.decision = f"{r.b.b_id} is also the match for another A listing"
            r.status, r.b = REVIEW, None

    for r in results:
        if r.status == MATCH:
            r.cheaper = cheaper(r.a, r.b)
    return results


# --- Writing -----------------------------------------------------------------


def write_matches(results: list[Result], path: Path) -> None:
    with open(path, "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["a_id", "b_id", "status", "cheaper"])
        for r in results:
            w.writerow([r.a.a_id, r.b.b_id if r.b else "", r.status, r.cheaper])


def write_reasons(results: list[Result], path: Path) -> None:
    """One line per (A listing, related B listing), plus one line for an A
    listing with nothing related, so every REVIEW can be checked by eye."""
    with open(path, "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(
            ["a_id", "a_listing", "a_size", "status", "decision",
             "b_id", "b_title", "b_size", "verdict", "reason"]
        )
        for r in results:
            head = [r.a.a_id, r.a.text, describe_size(r.a.size), r.status, r.decision]
            if not r.candidates:
                w.writerow(head + ["", "", "", "", "no B title shares the brand or name"])
            for c in r.candidates:
                verdict = "chosen" if r.b is c.b else c.verdict
                w.writerow(head + [c.b.b_id, c.b.title, describe_size(c.b.size), verdict, c.reason])


def run(store_a: str | Path, store_b: str | Path, output_dir: str | Path) -> list[Result]:
    results = match_all(read_rows(store_a), read_rows(store_b))
    out = Path(output_dir)
    out.mkdir(parents=True, exist_ok=True)
    write_matches(results, out / "matches.csv")
    write_reasons(results, out / "reasons.csv")
    return results
