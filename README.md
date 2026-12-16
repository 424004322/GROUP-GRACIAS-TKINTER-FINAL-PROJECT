# DangWise — Flower Budget Planner

Offline Python Tkinter desktop app that helps buyers navigate the Dangwa flower market:
check whether a recorded price is fair, see what is in season, find alternatives,
and build and track budget-based shopping lists.

> Prices and seasons are illustrative reference data, not live Dangwa data.

## Run
    python main.py          # Python 3.8+ (Tkinter and SQLite ship with Python)
    python -m unittest      # run the tests

`dangwise.db` is created next to the program on first launch. An older `dangwise.db`
is upgraded automatically; your prices, lists and items are kept.

## Files
| File | Purpose |
|---|---|
| `main.py` | Tkinter screens and button handlers |
| `database.py` | Database setup/upgrade, starter catalog, validation and business rules (no Tkinter) |
| `test_database.py` | Unit tests for `database.py` |

## Features
- **Home:** saved-list summary, "good buys now" (in season and not above baseline), price alerts
- **Explore & catalog:** 15 starter flowers; search, filter by role, add, update price/availability, delete
- **Details & substitutes:** description, baseline vs recorded price, vase life, care notes, alternatives
- **Budget builder:** splits the budget by role (focal / filler / greenery) per occasion, picks in-season,
  fairly priced flowers in suitable colors, and shows why each was picked plus an alternative
- **Saved lists & alerts:** add/edit/delete items, record actual spending, over-budget check,
  suggested alternative when an item is overpriced or unavailable
- **Care guide:** general freshness / reviving / warm-weather guide plus per-flower care

## Substitutes
Two kinds: *Matched look* (hand-curated lookalikes stored in the `flower_substitutes` table, with a note
on why they look alike) and *Same role* (any other available flower with the same bouquet role).
Unavailable flowers are never suggested.

## Limitations
Local single-user data only; "matched look" pairs are curated by the developers, not verified from images;
the builder is a simple scoring heuristic, not an optimal bouquet design.
