# TwoTheta · AI Engineer take-home: Same product, two stores

**Time:** about 2–3 hours. If you go over, tell us how long it took. We won't hold it against you.
**How:** build it with an AI coding agent: Claude Code, Codex CLI, Gemini CLI, Cursor, Copilot, or anything similar. Free tiers are fine.
**What we look at:** how well you drive the agent, as much as the code. You'll submit your agent sessions, and we read them closely.

---

## The situation

Kirana Compare is a small app in Hyderabad. It is a fictional client. Shoppers type what they want to buy, and the app tells them whether it's cheaper on Daily Basket or on ZoomCart, two quick-delivery grocery stores.

That only works if the app knows which listing on one store is the same product on the other. Today a person matches them by hand. The founder, Meera, wants a program to do it.

Here's Meera's note:

> The two stores write the same product in completely different ways. Sizes, brand names, word order, typos, all of it.
>
> A wrong match is much worse than no match. If we tell someone the 1 kg pack is cheaper on ZoomCart and it's really the 500 g pack, or a pack of two, they feel cheated and delete the app. If you're not sure, say so and we'll check it by hand.

That's all the specification there is. Nobody at Kirana Compare can answer questions. If something is unclear, make a call and write down what you decided.

## What's in the pack

| File | What it is |
|---|---|
| `data/store_a.csv` | Daily Basket's listings: brand, name, size and price in separate columns |
| `data/store_b.csv` | ZoomCart's listings, copied from its website: one title, a price as shown on the site, and availability |

There is no data dictionary.

## What to build

A command-line tool that runs like this (any language):

```
<your command> <store_a.csv> <store_b.csv> <output_dir>
```

It writes `matches.csv` into `output_dir`, with one line for every Daily Basket listing:

| Column | Meaning |
|---|---|
| `a_id` | The Daily Basket listing |
| `b_id` | The ZoomCart listing that is exactly the same product, or empty |
| `status` | `MATCH`, `NO_MATCH`, or `REVIEW` (a person should check it) |
| `cheaper` | For a match that ZoomCart has in stock: `A`, `B` or `SAME`. Otherwise empty |

Two rules:

1. **It must run offline.** No API calls while it runs. It has to be fast and free to run every night.
2. **Don't hardcode anything about these products.** We will run your tool on another pair of listings in the same format, with different brands and products.

## What to submit

A link to a Git repository (public, or shared with us) containing:

- **Your code.** Commit as you go; we read the history.
- **`agent-logs/`**: the full, unedited sessions with your AI agent. Include every session if you used more than one. In Claude Code, `/export` saves a session. Codex and Gemini CLI keep session files on your computer that you can copy in. Most editor chats have an export or copy option. If yours has none, paste the whole conversation into a text file.
- **`README.md`** that covers:
  - how to run it
  - how it works
  - the decisions you made where the brief was unclear, and why
  - where the agent got something wrong, and how you noticed
  - how you checked that your matches are right
  - what you would do next

After you submit, we'll meet in person. You'll walk us through your work and change something live.

We care more about your judgement than about how much you build.
