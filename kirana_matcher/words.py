"""Split listing text into words and match one listing's words against another's.

Nothing here knows about specific brands or products: the rules are about
spelling only (plurals, split words, short forms, one-letter typos).
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field

from .parsing import remove_size_text

# Runs of letters or digits (any script). Everything else is a separator.
_WORD = re.compile(r"[^\W_]+")


def words(text: str | None) -> list[str]:
    """Lowercase product words, with size and pack phrases removed."""
    return _WORD.findall(remove_size_text(text).casefold())


@dataclass
class WordMatch:
    unmatched: list[str]  # words we looked for and did not find
    remaining: list[str]  # words of the other text nobody claimed
    notes: list[str] = field(default_factory=list)  # every non-exact match


# --- One-word comparisons ----------------------------------------------------


def _plural(a: str, b: str) -> bool:
    return a + "s" == b or b + "s" == a or a + "es" == b or b + "es" == a


def _is_subsequence(short: str, long: str) -> bool:
    it = iter(long)
    return all(ch in it for ch in short)


def _short_form(a: str, b: str) -> bool:
    """One word is a short form of the other: "liq" for liquid, "pwdr" for powder.

    The short one needs at least 3 letters and the same first letter, and
    must either start the long word or be its consonants in order.
    """
    short, long = sorted((a, b), key=len)
    if len(short) < 3 or len(short) == len(long) or short[0] != long[0]:
        return False
    if not (short.isalpha() and long.isalpha()):
        return False
    if long.startswith(short):
        return True
    no_vowels = not any(ch in "aeiou" for ch in short[1:])
    return no_vowels and _is_subsequence(short, long)


def _edit_distance_at_most_one(a: str, b: str) -> bool:
    """True if a and b differ by one insert, delete, change or swap of neighbours."""
    if a == b:
        return True
    if abs(len(a) - len(b)) > 1:
        return False
    if len(a) == len(b):
        diffs = [i for i in range(len(a)) if a[i] != b[i]]
        if len(diffs) == 1:
            return True
        return (
            len(diffs) == 2
            and diffs[1] == diffs[0] + 1
            and a[diffs[0]] == b[diffs[1]]
            and a[diffs[1]] == b[diffs[0]]
        )
    short, long = sorted((a, b), key=len)
    for i in range(len(long)):
        if long[:i] + long[i + 1 :] == short:
            return True
    return False


def _typo(a: str, b: str) -> bool:
    """A one-letter typo between two long words ("poato" / "potato").

    Short words must match exactly: "mint"/"mind" or "lime"/"line" are
    different products, and a typo rule would hide that.
    """
    if min(len(a), len(b)) < 4 or max(len(a), len(b)) < 5:
        return False
    if a[0] != b[0] or not (a.isalpha() and b.isalpha()):
        return False
    return _edit_distance_at_most_one(a, b)


# --- Matching a list of words ------------------------------------------------


def match_words(wanted: list[str], available: list[str], fuzzy: bool) -> WordMatch:
    """Find each wanted word in `available`, using each available word once.

    Exact matches are taken first for every word, then plurals, then split
    or joined words, and only then (if `fuzzy`) short forms and typos, so a
    loose rule never takes a word another word matches exactly.
    """
    pending = list(wanted)
    remaining = list(available)
    notes: list[str] = []

    def take_single(rule, label: str | None) -> None:
        for w in list(pending):
            for i, b in enumerate(remaining):
                if rule(w, b):
                    pending.remove(w)
                    del remaining[i]
                    if label:
                        notes.append(f"{b}={w} ({label})")
                    break

    def take_joined() -> None:
        # A word written as two words in the other text: "toothpaste" / "tooth paste".
        for w in list(pending):
            for i in range(len(remaining) - 1):
                if remaining[i] + remaining[i + 1] == w:
                    notes.append(f"{remaining[i]} {remaining[i + 1]}={w} (joined)")
                    pending.remove(w)
                    del remaining[i : i + 2]
                    break
        # Two words here written as one word there.
        i = 0
        while i < len(pending) - 1:
            joined = pending[i] + pending[i + 1]
            if joined in remaining:
                notes.append(f"{joined}={pending[i]} {pending[i + 1]} (joined)")
                remaining.remove(joined)
                del pending[i : i + 2]
            else:
                i += 1

    take_single(lambda a, b: a == b, None)
    take_single(_plural, "plural")
    take_joined()
    if fuzzy:
        take_single(_short_form, "short form")
        take_single(_typo, "typo")
    return WordMatch(pending, remaining, notes)
