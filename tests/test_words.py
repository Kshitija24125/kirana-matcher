import pytest

from kirana_matcher.words import match_words, words


def test_words_drops_size_pack_and_punctuation():
    assert words("Honey (Bumble Bay) | 500 GM - Combo of 2") == ["honey", "bumble", "bay"]
    assert words("ORANGE & MANGO JUICE 6 x 200 ml") == ["orange", "mango", "juice"]
    assert words(None) == []


@pytest.mark.parametrize(
    "wanted, available",
    [
        (["noodles"], ["noodles"]),
        (["noodle"], ["noodles"]),  # plural
        (["tomatoes"], ["tomato"]),
        (["facewash"], ["face", "wash"]),  # joined
        (["hair", "oil"], ["hairoil"]),
        (["powder"], ["pwdr"]),  # short form
        (["liquid"], ["liq"]),
        (["shampoo"], ["shampo"]),  # one-letter typo
        (["vanilla"], ["vanila"]),
        (["almond"], ["almnod"]),  # swapped letters
    ],
)
def test_fuzzy_spellings_match(wanted, available):
    m = match_words(wanted, available, fuzzy=True)
    assert m.unmatched == [] and m.remaining == []


@pytest.mark.parametrize(
    "wanted, available",
    [
        (["mint"], ["mind"]),  # short words must be exact
        (["lime"], ["lemon"]),
        (["mango"], ["orange"]),
        (["almond"], ["salmond"]),  # first letter differs
        (["shampoo"], ["champoo"]),
        (["vanilla"], ["vnlla"]),  # two letters off
        (["ghee"], ["gh"]),  # short form too short
    ],
)
def test_different_words_do_not_match(wanted, available):
    m = match_words(wanted, available, fuzzy=True)
    assert m.unmatched == wanted


def test_no_fuzzy_rules_when_fuzzy_is_off():
    m = match_words(["shampoo"], ["shampo"], fuzzy=False)
    assert m.unmatched == ["shampoo"]


def test_exact_match_wins_over_typo():
    # "lemon" must take "lemon", not let a looser rule steal it first.
    m = match_words(["lemons", "lemon"], ["lemon", "lemons"], fuzzy=True)
    assert m.unmatched == [] and m.notes == []


def test_unclaimed_words_are_left_over():
    m = match_words(["bumble", "bay", "honey"], ["bumble", "bay", "gold", "honey"], fuzzy=True)
    assert m.unmatched == [] and m.remaining == ["gold"]
