# Kirana Compare: same product, two stores

This tool reads Daily Basket's listings (store A) and ZoomCart's listings (store B). For every Daily Basket listing, it finds the ZoomCart listing that is exactly the same product, or says it can't. Then it says which store is cheaper.

The brief is in [`BRIEF.md`](BRIEF.md).

 AI tools:

- **Claude Code** wrote the code.

 transcripts are in [`agent-logs/`](agent-logs/).

## How to run it

You need Python 3.10 or newer. The tool uses only the standard library, runs offline and makes no API calls.

```bash
python -m kirana_matcher data/store_a.csv data/store_b.csv output
```

This writes two files into `output/`:

- `matches.csv`: one row per Daily Basket listing, with `a_id`, `b_id`, `status` and `cheaper`, as the brief asks.
- `reasons.csv`: every candidate the tool looked at, and why it was chosen or rejected. A person checking a REVIEW row starts here.

Tests:

```bash
pip install pytest
python -m pytest
```

Evaluation against my hand-made answer key:

```bash
python eval/evaluate.py                     # output/matches.csv vs eval/golden.csv
python eval/evaluate.py <matches.csv> <golden.csv>
```

It exits with code 1 if there is any wrong match.

### Files

| Path | What it is |
|---|---|
| `kirana_matcher/parsing.py` | Reads prices, stock, sizes and pack counts |
| `kirana_matcher/words.py` | Turns text into words and compares them |
| `kirana_matcher/matcher.py` | Checks each pair, decides the status, writes both CSVs |
| `kirana_matcher/__main__.py` | The command line |
| `tests/` | Unit tests. Matcher tests use made-up brands only |
| `eval/golden.csv` | My hand-made answer key for `data/` |
| `eval/evaluate.py` | Compares a `matches.csv` with an answer key |
| `eval/unseen/` | A second test set with invented brands, its answer key, and notes |

## How it works

1. **Read the price.** Ignore any number after "MRP" (also "M.R.P"), and use what is left. If no price or more than one price is left, the price is unknown.
2. **Read the stock.** A ZoomCart item is in stock only if its availability says "In stock".
3. **Read the size.** Convert it to g, ml or pieces (1 kg = 1000 g, 0.5 LTR = 500 ml, 20N = 20 pcs). Read the pack count from forms like `x 2`, `Pack of 3`, `Combo of 2` and `6 x 200 ml`. The default is 1. If the size or pack count can't be read with certainty, it is unknown. The tool never guesses.
4. **Turn the ZoomCart title into words.** Remove the size and pack text, lowercase it, and drop punctuation.
5. **Compare words.** Every word of A's brand and name must be found in B's title. A word counts as found if it is exact, plural, split or joined (`tooth paste` = `toothpaste`), a short form (`pwdr`, `liq`),or a small typo. A typo is accepted only if the word has 5 or more letters, starts with the same letter, and differs by just one letter, like Bttermilk for Buttermilk
6. **Compare size.** Size, unit and pack count must be exactly equal.
7. **Give each candidate a verdict:**
   - `clean`: brand, name and size all match, with no leftover words.
   - `extra_words`: everything matches, but B's title has extra words, like "Plus".
   - `partial_brand`: name and size match, but only part of A's brand is in the title, like "Brew Select" for "Brew House".
   - `size_unreadable`: brand and name match, but B's size can't be read.
   - `rejected`: anything else.
8. **Decide the status:**
   - Exactly one clean candidate: `MATCH`.
   - Two clean candidates, or one ZoomCart listing claimed by two Daily Basket rows: `REVIEW`.
   - No clean candidate, but an `extra_words`, `partial_brand` or `size_unreadable` one: `REVIEW`.
   - Nothing close: `NO_MATCH`.
9. **Fill `cheaper`** only for a `MATCH` where ZoomCart has the item in stock and both prices are known. SAME means both prices are exactly equal, for example ₹325 and ₹325.00. Prices are stored as exact decimals, not floats, so ₹14.50 and ₹14.5 count as the same.

## Decisions I made where the brief was unclear

- **Rules, not an LLM.** The brief asks for a tool that runs offline, fast and free every night. Rules are also predictable and easy to explain when a match is questioned.
- **Selling price, not MRP.** In `MRP ₹70 | ₹61`, I use 61, because that is what the shopper pays. The MRP can come before or after the price.
- **Daily Basket items are treated as in stock.** Store A has no availability column.
- **"In stock" must be exact.** Anything else, like "Out of stock" or "In stock - 2 left", counts as not in stock, and `cheaper` stays empty. This only affects `cheaper`, never the match.
- **Multipacks never match a single pack.** I don't divide the price of a pack of 2. Meera named "a pack of two" as exactly the mistake she fears.
- **Pack counts must be equal on both sides**, not both 1. Another dataset may have multipacks in store A too.
- **Lookalike brands are a different product line.** If B's title has the full brand plus an extra word (Plus, Select, Premium), I ignore it when a clean candidate exists. If it's the only candidate, it goes to REVIEW, because harmless words like "pouch" or "new" also happen.
- **A shortened brand goes to REVIEW** if the name and size match and there's no clean candidate. ZoomCart may write a brand short, and I don't want to lose those matches completely.
- **An unreadable size goes to REVIEW** if the brand and name match.
- **Typos and short forms count as a clean MATCH.** This applies to `Bttermilk`, `Whle`, `Pwdr` and `Liq`. The limits are tight, and every case is written in `reasons.csv`. Otherwise about 8 good matches on `data/` would need a person.
- **A pack word without a count** ("Value Pack", "Pack of two") makes the size unknown, so the row goes to REVIEW.
- **`b_id` is filled only for MATCH.** The brief says `b_id` is the listing that is exactly the same product, and a REVIEW row isn't confirmed. The candidates for REVIEW rows are in `reasons.csv`.

## Where the agent got things wrong, and how I noticed

- **It offered to write the answer key itself.** I refused and made `eval/golden.csv` by hand before any code existed. Otherwise the agent would be grading its own work.
- **It planned to take the last number in the price as the selling price.** That breaks on formats like `₹61 (MRP ₹70)`. I asked it to remove the number after "MRP" instead.
- **It planned to require a pack count of 1 on both sides.** That only works because every store A item here is a single pack. I changed it to "equal on both sides".
- **It planned to reject any candidate with a leftover word.** On new data, harmless words like "pouch" would lose real matches. I changed it to REVIEW when there is no clean candidate.

## How I checked that the matches are right

- **Answer key for `data/`.** Before writing any code, I matched all 49 Daily Basket listings by hand (`eval/golden.csv`). The tool gets all 37 matches right, with **0 wrong matches, 0 missed matches and 0 wrong `cheaper` values**. The only difference is A011, explained above.
- **An unseen test set with invented brands** (`eval/unseen/`: 15 Daily Basket and 24 ZoomCart listings). It covers multipacks, lookalike and shortened brands, flavours, typos, new units (`0.25 L`, `12 N`, `1500 GM`), a new MRP format, stock and an unreadable size. The agent wrote this set and its answer key from the brief, without reading the matcher. I checked every row of the answer key myself and fixed A008. After the price fix, the tool gets **9 of 9 matches right, with 0 wrong, 0 missed and 0 wrong `cheaper`**, and 2 REVIEW rows.
- **134 unit tests.** The matcher tests use made-up brands only. No brand or product word from the data is in the code.
- **The evaluation script itself.** I added deliberate mistakes to a copy of `matches.csv`, and the script caught every one.

## What I would do next
 
**1. Let an LLM help a person with REVIEW rows.**
The nightly tool stays offline, as the brief asks. After it runs, a separate script sends only the REVIEW rows to an LLM, with both listings. The LLM suggests whether they are the same product and says why. A person reads the suggestion and makes the final call. The LLM only saves the person time. It never decides on its own, because a wrong match costs more than a slow check. If the LLM is down, the nightly output still works.
 
Later, if one LLM call isn't enough, this could become an agent (for example with Google ADK). It could open both product pages, compare the package photo and the weight, and then suggest an answer with that evidence. A person would still approve it.
 
**2. Read more formats.**
ZoomCart and other stores will write things I haven't seen yet. Today these give "unknown", which is safe but sends rows to REVIEW or leaves `cheaper` empty:
 
- counts in words: `Pack of two`, `Pack of three`
- prices like `Was ₹70 now ₹61` or `M R P ₹70` with spaces

For each new format, I would add a test first, then the fix, and rerun both evaluations to check nothing else broke.
 
**3. Remember a person's decisions.**
When a person settles a REVIEW row, save the answer. The next night, the tool uses it instead of asking again, so the REVIEW list gets shorter over time.

 
