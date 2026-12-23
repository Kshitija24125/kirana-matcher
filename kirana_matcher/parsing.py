"""Parse prices, availability, sizes and pack counts from listing text.

Every parser returns None when it cannot read its input with certainty.
None means "unknown", and the matcher must never treat unknown as a match.
Nothing here knows about specific brands or products.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from decimal import Decimal, InvalidOperation

# --- Numbers -----------------------------------------------------------------

# A plain number, optionally with thousands separators (1,000 or 1,29,999)
# and a decimal part. The lookbehind stops us reading digits out of a word,
# but allows a leading "x" so that "2x100g" still reads as 100 g.
_NUMBER_BODY = r"(?:\d{1,3}(?:,\d{2,3})+|\d+)(?:\.\d+)?"
_NUMBER = rf"(?<![a-wyzA-WYZ0-9_.]){_NUMBER_BODY}"


def _to_decimal(text: str) -> Decimal | None:
    try:
        return Decimal(text.replace(",", ""))
    except InvalidOperation:
        return None


# --- Price -------------------------------------------------------------------

_CURRENCY = r"(?:₹|rs\.?|inr)"
# "MRP" (or "M.R.P."), optional ":" and currency, then the number to ignore.
# The number uses no lookbehind: it sits right after "MRP" or a currency, so a
# glued "rs20" or "Rs.70" must still be read and removed as the MRP.
_MRP = re.compile(
    rf"m\.?r\.?p\.?\s*:?\s*(?:{_CURRENCY}\s*)?{_NUMBER_BODY}", re.IGNORECASE
)
_CURRENCY_RE = re.compile(_CURRENCY, re.IGNORECASE)
_PRICE_NUMBER = re.compile(_NUMBER)


def parse_price(text: str | None) -> Decimal | None:
    """Return the selling price, ignoring any number that follows "MRP".

    After the MRP is removed exactly one number must be left; zero or
    several numbers mean we can't tell which is the price, so return None.
    """
    if text is None:
        return None
    without_mrp = _MRP.sub(" ", text)
    without_currency = _CURRENCY_RE.sub(" ", without_mrp)
    numbers = _PRICE_NUMBER.findall(without_currency)
    if len(numbers) != 1:
        return None
    price = _to_decimal(numbers[0])
    if price is None or price <= 0:
        return None
    return price


# --- Availability ------------------------------------------------------------


def is_in_stock(availability: str | None) -> bool:
    """True only if the field says "In stock" (any case, extra spaces ignored)."""
    if availability is None:
        return False
    return " ".join(availability.split()).casefold() == "in stock"


# --- Size --------------------------------------------------------------------

# Spelling of each unit -> (base unit, multiplier to reach the base unit).
_UNITS: dict[str, tuple[str, Decimal]] = {}
for _names, _base, _factor in [
    (("g", "gm", "gms", "gram", "grams", "gramme", "grammes"), "g", "1"),
    (("kg", "kgs", "kilo", "kilos", "kilogram", "kilograms"), "g", "1000"),
    (("ml", "mls", "millilitre", "millilitres", "milliliter", "milliliters"), "ml", "1"),
    (("l", "ltr", "ltrs", "litre", "litres", "liter", "liters"), "ml", "1000"),
    (("pc", "pcs", "piece", "pieces", "n", "nos"), "pcs", "1"),
]:
    for _name in _names:
        _UNITS[_name] = (_base, Decimal(_factor))

# Longest spelling first, so "ltr" wins over "l" and "gms" over "g".
_UNIT = "|".join(sorted(map(re.escape, _UNITS), key=len, reverse=True))
# A quantity: number, optional space, unit, and no letter straight after
# (so "5 litres" is read whole and "2 large" is not read as 2 litres).
_QUANTITY = rf"(?P<num>{_NUMBER})\s*(?P<unit>{_UNIT})(?![a-z])"
_QUANTITY_RE = re.compile(_QUANTITY, re.IGNORECASE)

# Pack-count forms. "6 x 200 ml" and "200 ml x 6" are only read as packs when
# the multiplier sits right next to a quantity.
_MULT = r"[x×*]"
# Same quantity pattern without named groups, for use inside other patterns.
_QUANTITY_PLAIN = _QUANTITY.replace("?P<num>", "?:").replace("?P<unit>", "?:")
_PACK_PATTERNS = [
    re.compile(r"\b(?:pack|combo|set)\s+of\s+(?P<n>\d+)\b", re.IGNORECASE),
    re.compile(rf"(?<![\w.])(?P<n>\d+)\s*{_MULT}\s*(?={_QUANTITY_PLAIN})", re.IGNORECASE),
    re.compile(rf"{_QUANTITY_PLAIN}\s*{_MULT}\s*(?P<n>\d+)(?![\w.])", re.IGNORECASE),
]
# Signs of a pack that we failed to read. If any survive after the known
# forms are removed, the pack count is unknown rather than 1.
_UNREAD_PACK = re.compile(
    rf"\b(?:pack|packs|combo|multipack|set\s+of)\b|(?<![a-z]){_MULT}\s*\d",
    re.IGNORECASE,
)


@dataclass(frozen=True)
class Quantity:
    amount: Decimal  # in base units
    unit: str  # "g", "ml" or "pcs"


@dataclass(frozen=True)
class Size:
    amount: Decimal
    unit: str
    pack_count: int


def _tidy(amount: Decimal) -> Decimal:
    """Drop trailing zeros without scientific notation: 500.0 -> 500, 1.50 -> 1.5."""
    if amount == amount.to_integral_value():
        return amount.quantize(Decimal(1))
    return amount.normalize()


def parse_quantity(text: str | None) -> Quantity | None:
    """Return the single size in the text, converted to g, ml or pcs.

    None if there is no size, if there are two different sizes, or if a
    piece count is not a whole number.
    """
    if not text:
        return None
    found: set[Quantity] = set()
    for m in _QUANTITY_RE.finditer(text):
        number = _to_decimal(m.group("num"))
        if number is None or number <= 0:
            return None
        base, factor = _UNITS[m.group("unit").lower()]
        amount = number * factor
        if base == "pcs" and amount != amount.to_integral_value():
            return None
        found.add(Quantity(_tidy(amount), base))
    if len(found) != 1:
        return None
    return found.pop()


def parse_pack_count(text: str | None) -> int | None:
    """Return how many units are sold together; 1 if nothing says otherwise.

    None if two forms disagree, the count is 0, or the text mentions a pack
    in a way we can't read (e.g. "Value Pack", "Pack of two").
    """
    if text is None:
        return None
    counts: set[int] = set()
    rest = text
    for pattern in _PACK_PATTERNS:
        for m in pattern.finditer(rest):
            counts.add(int(m.group("n")))
        rest = pattern.sub(" ", rest)
    if _UNREAD_PACK.search(rest):
        return None
    if len(counts) > 1 or 0 in counts:
        return None
    return counts.pop() if counts else 1


def parse_size(text: str | None) -> Size | None:
    """Return size and pack count together, or None if either is unknown."""
    quantity = parse_quantity(text)
    pack_count = parse_pack_count(text)
    if quantity is None or pack_count is None:
        return None
    return Size(quantity.amount, quantity.unit, pack_count)


def remove_size_text(text: str | None) -> str:
    """Return the text with every size and pack phrase replaced by a space.

    Used to get the product words of a title without "500 ML x 3" or
    "(Pack of 2)" in them.
    """
    if not text:
        return ""
    for pattern in _PACK_PATTERNS:
        text = pattern.sub(" ", text)
    return _QUANTITY_RE.sub(" ", text)


def describe_size(size: Size | None) -> str:
    """Short readable form for reasons.csv, e.g. "500 ml x3"."""
    if size is None:
        return "unreadable"
    return f"{size.amount} {size.unit} x{size.pack_count}"
