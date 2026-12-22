"""End-to-end matcher tests on made-up brands (none of them are in data/)."""

import csv
import subprocess
import sys
from pathlib import Path

from kirana_matcher.matcher import match_all, run

ROOT = Path(__file__).resolve().parent.parent


def a(a_id, brand, name, size, price="100"):
    return {"a_id": a_id, "brand": brand, "name": name, "size": size, "price": price}


def b(b_id, title, price="₹100", availability="In stock"):
    return {"b_id": b_id, "title": title, "price": price, "availability": availability}


def outcome(a_rows, b_rows):
    """{a_id: (status, b_id, cheaper)}"""
    return {
        r.a.a_id: (r.status, r.b.b_id if r.b else "", r.cheaper)
        for r in match_all(a_rows, b_rows)
    }


# --- MATCH -------------------------------------------------------------------


def test_same_product_written_differently_matches():
    res = outcome(
        [
            a("A1", "Bumble Bay", "Wild Honey", "1 kg", "300"),
            a("A2", "Nimbu Fresh", "Floor Cleaner - Lemon", "500 ml", "90"),
            a("A3", "Tarawood", "Hair Oil", "200 ml", "120"),
        ],
        [
            b("B1", "WILD HONEY (BUMBLE BAY), 1000 GM", "MRP ₹350 | ₹280"),
            b("B2", "Nimbu Fresh Lemon Flor Cleanr | 0.5 LTR", "Rs. 95.00"),
            b("B3", "Tarawood Hairoil 200ML", "INR 120.00"),
        ],
    )
    assert res["A1"] == ("MATCH", "B1", "B")
    assert res["A2"][:2] == ("MATCH", "B2") and res["A2"][2] == "A"
    assert res["A3"] == ("MATCH", "B3", "SAME")


def test_short_forms_match_but_two_letter_typos_do_not():
    res = outcome([a("A1", "Nimbu Fresh", "Floor Cleaner", "500 ml")],
                  [b("B1", "Nimbu Fresh Flr Clnr 500 ml")])
    # "flr" is a short form of floor (consonants in order), "clnr" of cleaner.
    assert res["A1"][0] == "MATCH"
    res = outcome([a("A1", "Nimbu Fresh", "Mango Squash", "500 ml")],
                  [b("B1", "Nimbu Fresh Mngoo Sqaush 500 ml")])
    assert res["A1"][0] == "NO_MATCH"


def test_multipacks_on_both_sides_match_when_counts_equal():
    res = outcome(
        [a("A1", "Lotus Leaf", "Bath Soap (Pack of 3)", "100 g")],
        [b("B1", "Lotus Leaf Bath Soap 100 g x 3"), b("B2", "Lotus Leaf Bath Soap 100 g")],
    )
    assert res["A1"] == ("MATCH", "B1", "SAME")


# --- Size, unit and pack must be exactly equal --------------------------------


def test_different_size_or_pack_is_no_match():
    res = outcome(
        [a("A1", "Bumble Bay", "Wild Honey", "500 g")],
        [
            b("B1", "Bumble Bay Wild Honey 1 kg"),
            b("B2", "Bumble Bay Wild Honey 500 g - Combo of 2"),
            b("B3", "Bumble Bay Wild Honey 2 x 250 g"),  # same total, still different
            b("B4", "Bumble Bay Wild Honey 500 ml"),  # different unit
        ],
    )
    assert res["A1"] == ("NO_MATCH", "", "")


# --- Unreadable size --------------------------------------------------------


def test_unreadable_b_size_with_matching_brand_and_name_is_review():
    res = outcome([a("A1", "Bumble Bay", "Wild Honey", "500 g")],
                  [b("B1", "Bumble Bay Wild Honey Value Pack")])
    assert res["A1"] == ("REVIEW", "", "")


def test_unreadable_b_size_with_other_brand_is_no_match():
    res = outcome([a("A1", "Bumble Bay", "Wild Honey", "500 g")],
                  [b("B1", "Hive Hills Wild Honey")])
    assert res["A1"] == ("NO_MATCH", "", "")


def test_unreadable_a_size_is_review():
    res = outcome([a("A1", "Bumble Bay", "Wild Honey", "a jar")],
                  [b("B1", "Bumble Bay Wild Honey 500 g")])
    assert res["A1"][0] == "REVIEW"


# --- Extra words ------------------------------------------------------------


def test_extra_word_candidate_is_skipped_when_a_clean_one_exists():
    res = outcome(
        [a("A1", "Tarawood", "Hair Oil", "200 ml")],
        [b("B1", "Tarawood Plus Hair Oil 200 ml"), b("B2", "Tarawood Hair Oil, 200 ml")],
    )
    assert res["A1"][:2] == ("MATCH", "B2")


def test_extra_word_candidate_alone_is_review():
    res = outcome([a("A1", "Tarawood", "Hair Oil", "200 ml")],
                  [b("B1", "Tarawood Select Hair Oil 200 ml")])
    assert res["A1"] == ("REVIEW", "", "")


def test_partial_brand_with_same_name_and_size_is_review():
    # A says "Bumble Bay", B says "Bumble Gold": maybe the same brand written short.
    res = outcome([a("A1", "Bumble Bay", "Wild Honey", "500 g")],
                  [b("B1", "Bumble Gold Wild Honey 500 g")])
    assert res["A1"] == ("REVIEW", "", "")


def test_partial_brand_is_ignored_when_a_clean_candidate_exists():
    res = outcome(
        [a("A1", "Bumble Bay", "Wild Honey", "500 g")],
        [b("B1", "Bumble Gold Wild Honey 500 g"), b("B2", "Wild Honey (Bumble Bay), 500 gm")],
    )
    assert res["A1"][:2] == ("MATCH", "B2")


def test_partial_brand_with_different_size_or_name_is_no_match():
    res = outcome(
        [a("A1", "Bumble Bay", "Wild Honey", "500 g")],
        [
            b("B1", "Bumble Gold Wild Honey 1 kg"),  # size differs
            b("B2", "Bumble Gold Forest Honey 500 g"),  # name differs
            b("B3", "Hive Hills Wild Honey 500 g"),  # no brand word at all
        ],
    )
    assert res["A1"] == ("NO_MATCH", "", "")


def test_different_variant_is_no_match():
    res = outcome([a("A1", "Sunny Grove", "Juice - Mango", "1 L")],
                  [b("B1", "Sunny Grove Juice - Orange 1 L")])
    assert res["A1"] == ("NO_MATCH", "", "")


# --- Ambiguity --------------------------------------------------------------


def test_two_clean_candidates_is_review():
    res = outcome(
        [a("A1", "Tarawood", "Hair Oil", "200 ml")],
        [b("B1", "Tarawood Hair Oil 200 ml"), b("B2", "HAIR OIL (TARAWOOD) 200ML")],
    )
    assert res["A1"] == ("REVIEW", "", "")


def test_b_listing_claimed_by_two_a_rows_is_review_for_both():
    res = outcome(
        [a("A1", "Tarawood", "Hair Oil", "200 ml"), a("A2", "Tarawood", "Hair Oil", "200 ml")],
        [b("B1", "Tarawood Hair Oil 200 ml")],
    )
    assert res["A1"] == ("REVIEW", "", "") and res["A2"] == ("REVIEW", "", "")


# --- Price and stock --------------------------------------------------------


def test_cheaper_needs_stock_and_both_prices_but_status_stays_match():
    res = outcome(
        [
            a("A1", "Kavya", "Ghee", "500 ml", "300"),
            a("A2", "Kavya", "Ghee", "1 L", "550"),
            a("A3", "Kavya", "Ghee", "200 ml", ""),
        ],
        [
            b("B1", "Kavya Ghee 500 ml", "", "Currently unavailable"),
            b("B2", "Kavya Ghee 1 L", "", "In stock"),
            b("B3", "Kavya Ghee 200 ml", "₹120", "In stock"),
        ],
    )
    assert res == {
        "A1": ("MATCH", "B1", ""),
        "A2": ("MATCH", "B2", ""),
        "A3": ("MATCH", "B3", ""),
    }


# --- Messy input ------------------------------------------------------------


def test_missing_values_do_not_crash():
    res = outcome(
        [{"a_id": "A1"}, {"a_id": "A2", "brand": "Kavya", "name": "", "size": ""}, {}],
        [{"b_id": "B1"}, {"title": "Kavya Ghee 1 L"}],
    )
    assert [s for s, _, _ in res.values()] == ["NO_MATCH", "NO_MATCH", "NO_MATCH"]


def _write(path, text):
    path.write_text(text, encoding="utf-8")
    return path


def test_empty_files_do_not_crash(tmp_path):
    empty_a = _write(tmp_path / "a.csv", "")
    empty_b = _write(tmp_path / "b.csv", "")
    assert run(empty_a, empty_b, tmp_path / "out") == []
    assert (tmp_path / "out" / "matches.csv").read_text() == "a_id,b_id,status,cheaper\n"

    a_file = _write(tmp_path / "a2.csv", "a_id,brand,name,size,price\nA1,Kavya,Ghee,1 L,500\n")
    results = run(a_file, empty_b, tmp_path / "out2")
    assert [r.status for r in results] == ["NO_MATCH"]


# --- Command line and reasons.csv -------------------------------------------


def test_command_line_writes_both_files(tmp_path):
    a_file = _write(
        tmp_path / "a.csv",
        "a_id,brand,name,size,price\n"
        "A1,Tarawood,Hair Oil,200 ml,120\n"
        "A2,Kavya,Ghee,500 ml,300\n",
    )
    b_file = _write(
        tmp_path / "b.csv",
        "b_id,title,price,availability\n"
        'B1,"Tarawood Plus Hair Oil, 200 ml",₹110,In stock\n'
        "B2,KAVYA GHEE 500 ML,MRP ₹320 | ₹290,In stock\n",
    )
    out = tmp_path / "out"
    proc = subprocess.run(
        [sys.executable, "-m", "kirana_matcher", str(a_file), str(b_file), str(out)],
        cwd=ROOT, capture_output=True, text=True,
    )
    assert proc.returncode == 0, proc.stderr

    with open(out / "matches.csv", newline="") as f:
        rows = list(csv.DictReader(f))
    assert rows == [
        {"a_id": "A1", "b_id": "", "status": "REVIEW", "cheaper": ""},
        {"a_id": "A2", "b_id": "B2", "status": "MATCH", "cheaper": "B"},
    ]

    with open(out / "reasons.csv", newline="") as f:
        reasons = list(csv.DictReader(f))
    a1 = [r for r in reasons if r["a_id"] == "A1"]
    assert a1[0]["b_id"] == "B1" and a1[0]["verdict"] == "extra_words"
    assert "plus" in a1[0]["reason"]
    a2 = [r for r in reasons if r["a_id"] == "A2"]
    assert a2[0]["verdict"] == "chosen"


def test_command_line_reports_missing_file(tmp_path):
    proc = subprocess.run(
        [sys.executable, "-m", "kirana_matcher", "nope.csv", "nope.csv", str(tmp_path)],
        cwd=ROOT, capture_output=True, text=True,
    )
    assert proc.returncode == 1 and "error" in proc.stderr
