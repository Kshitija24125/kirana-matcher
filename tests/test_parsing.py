import csv
from decimal import Decimal
from pathlib import Path

import pytest

from kirana_matcher.parsing import (
    Quantity,
    Size,
    is_in_stock,
    parse_pack_count,
    parse_price,
    parse_quantity,
    parse_size,
)

DATA = Path(__file__).resolve().parent.parent / "data"


# --- Price -------------------------------------------------------------------


@pytest.mark.parametrize(
    "text, expected",
    [
        ("₹81", "81"),
        ("₹ 160", "160"),
        ("Rs. 62.00", "62.00"),
        ("Rs.62.00", "62.00"),
        ("INR 63.00", "63.00"),
        ("₹14.50", "14.50"),
        ("MRP ₹70 | ₹61", "61"),
        ("₹61 (MRP ₹70)", "61"),  # MRP written after the price
        ("M.R.P.: Rs. 70 Rs. 61", "61"),
        ("mrp 70, now 61", "61"),
        ("₹1,299", "1299"),
        # MRP with the currency glued to the number
        ("rs 18 (MRP rs20)", "18"),
        ("rs 175 (MRP rs190)", "175"),
        ("MRP inr70 | inr61", "61"),
        ("MRP Rs.70 | Rs.61", "61"),
        ("rs 18 (M.R.P rs20)", "18"),
        # digits inside a word are not a price
        ("Model B12 ₹61", "61"),
    ],
)
def test_parse_price(text, expected):
    assert parse_price(text) == Decimal(expected)


@pytest.mark.parametrize(
    "text",
    [
        None,
        "",
        "   ",
        "Price on request",
        "MRP ₹70",  # only an MRP, no selling price
        "₹61 ₹55",  # two candidate prices: don't pick one
        "₹0",
    ],
)
def test_parse_price_unknown(text):
    assert parse_price(text) is None


# --- Availability ------------------------------------------------------------


@pytest.mark.parametrize("text", ["In stock", "IN STOCK", "in stock", "  In  stock "])
def test_in_stock(text):
    assert is_in_stock(text) is True


@pytest.mark.parametrize(
    "text", [None, "", "Currently unavailable", "Out of stock", "Not in stock"]
)
def test_not_in_stock(text):
    assert is_in_stock(text) is False


# --- Quantity ----------------------------------------------------------------


@pytest.mark.parametrize(
    "text, amount, unit",
    [
        ("250 g", "250", "g"),
        ("50g", "50", "g"),
        ("200GM", "200", "g"),
        ("100 gms", "100", "g"),
        ("1 kg", "1000", "g"),
        ("1 KG", "1000", "g"),
        ("1.5 kg", "1500", "g"),
        ("500 ml", "500", "ml"),
        ("1000ml", "1000", "ml"),
        ("1 L", "1000", "ml"),
        ("1 Ltr", "1000", "ml"),
        ("0.5 LTR", "500", "ml"),
        ("2 LITRE", "2000", "ml"),
        ("5 litres", "5000", "ml"),
        ("20 pcs", "20", "pcs"),
        ("20N", "20", "pcs"),
        ("1,000 g", "1000", "g"),
        # inside a full title
        ("Golconda Grains Sona Masoori Rice, 1000 gm", "1000", "g"),
        ("Crispo Poato Chips - Cream & Onion | 90g", "90", "g"),
        ("LITTLE BLOOM BABY DIAPERS MEDIUM 20N", "20", "pcs"),
        ("Some Juice 6 x 200 ml", "200", "ml"),
        ("Some Juice 2x100g", "100", "g"),
        ("Water 2000 ML (Pack of 2)", "2000", "ml"),
    ],
)
def test_parse_quantity(text, amount, unit):
    assert parse_quantity(text) == Quantity(Decimal(amount), unit)


def test_equal_sizes_written_differently_compare_equal():
    assert parse_quantity("1 kg") == parse_quantity("1000 GM")
    assert parse_quantity("0.5 LTR") == parse_quantity("500 ml")


@pytest.mark.parametrize(
    "text",
    [
        None,
        "",
        "Toothpaste Herbal",  # no size at all
        "Rice 1 kg + 200 g free",  # two different sizes
        "Eggs 1.5 pcs",  # pieces must be whole
        "Oil 0 L",
        "Model B12 Brush",  # digits inside a word are not a size
        "Pack of 2 large",  # "l" must be a whole word
    ],
)
def test_parse_quantity_unknown(text):
    assert parse_quantity(text) is None


def test_same_size_written_twice_is_fine():
    assert parse_quantity("1 L (1000 ml)") == Quantity(Decimal("1000"), "ml")


# --- Pack count --------------------------------------------------------------


@pytest.mark.parametrize(
    "text, expected",
    [
        ("Turmeric Powder 200 g", 1),
        ("Packaged Drinking Water 1 L", 1),  # "packaged" is not "pack"
        ("Water 2000 ML (Pack of 2)", 2),
        ("Chips, 90 g - Combo of 2", 2),
        ("Toothpaste, 100g - Combo of 3", 3),
        ("Toor Dal 1 KG x 2", 2),
        ("Dishwash Liquid 500 ML x 3", 3),
        ("Coffee | 100 g x 2", 2),
        ("Juice 6 x 200 ml", 6),
        ("Juice 6x200ml", 6),
        ("Juice 200 ml × 6", 6),
        ("Soap set of 4, 100 g", 4),
        ("Tea 250g (Pack of 2) 250 g x 2", 2),  # two forms that agree
        ("Pack of 1, 500 g", 1),
    ],
)
def test_parse_pack_count(text, expected):
    assert parse_pack_count(text) == expected


@pytest.mark.parametrize(
    "text",
    [
        None,
        "Tea 250 g (Pack of 2) x 3",  # forms disagree
        "Biscuits Value Pack 200 g",  # mentions a pack, no count
        "Biscuits Pack of two 200 g",  # count in words
        "Juice Multipack 200 ml",
        "Chips 90 g Combo",
        "Pack of 0, 500 g",
        "Chips x 2, 90 g",  # stray multiplier not next to the size
    ],
)
def test_parse_pack_count_unknown(text):
    assert parse_pack_count(text) is None


# --- Size (quantity + pack) --------------------------------------------------


def test_parse_size():
    assert parse_size("Coffee | 100 g x 2") == Size(Decimal("100"), "g", 2)
    assert parse_size("Juice 6 x 200 ml") == Size(Decimal("200"), "ml", 6)
    assert parse_size("Milk | 1 Ltr") == Size(Decimal("1000"), "ml", 1)


def test_parse_size_unknown_if_either_part_unknown():
    assert parse_size("Toothpaste Herbal") is None
    assert parse_size("Biscuits Value Pack 200 g") is None


# --- Every row in the sample data must parse ---------------------------------
# This checks the parsers handle every format the sample uses. It does not
# check matching, and no product data is used in the code itself.


def _rows(name):
    with open(DATA / name, newline="", encoding="utf-8") as f:
        return list(csv.DictReader(f))


def test_every_store_a_size_parses():
    for row in _rows("store_a.csv"):
        size = parse_size(row["size"])
        assert size is not None, row
        assert size.pack_count == 1, row
        assert parse_price(row["price"]) is not None, row


def test_every_store_b_title_parses():
    for row in _rows("store_b.csv"):
        assert parse_size(row["title"]) is not None, row


def test_store_b_prices_match_stock():
    for row in _rows("store_b.csv"):
        price = parse_price(row["price"])
        if is_in_stock(row["availability"]):
            assert price is not None, row
        else:
            assert price is None, row
