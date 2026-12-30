# Bike-Sharing Operations Dashboard

Analysis of the UCI Bike Sharing dataset (hourly + daily rentals). No prediction model.
Python 3.11+, NumPy, Matplotlib only (pytest for tests).

## Get the data
Download the official ZIP from the UCI Bike Sharing Dataset page, extract it, and put
`hour.csv` and `day.csv` in one folder (e.g. `data/`).

## Run
    python main.py --data-dir data --out output
    python main.py --data-dir data --season 3 --peak-frac 0.85      # select a season, peaks = >=85% of max
    python main.py --data-dir data --month 7 --year 2012 --peak-n 4 --low-n 5
    python main.py --data-dir data --check-dates 2011-01-01,2012-06-15
    python main.py --data-dir data --interactive                    # pick season/month repeatedly
    python main.py --demo                                           # SYNTHETIC data, for trying the app
    python -m pytest -q

Outputs in `--out`: six PNG plots, `summary.txt`, `crosscheck.csv`.

## Requirement -> where it lives
| Requirement | Code |
|---|---|
| Load + validate numeric fields | `loader.py` (`load_hours`, `load_days`) |
| Patterns by hour / weekday-weekend / season / weather | `analysis.py` (`analyze`) |
| Configurable peaks and low periods | `AnalysisConfig` (`peak_n`/`peak_frac`, `low_n`/`low_frac`), `peak_hours`, `low_hours`, `contiguous_blocks` |
| Casual vs registered | `analysis.compare_riders` (volume, weekend/weekday ratio, rain/clear ratio, peak hours, profile correlation) |
| Hourly vs daily cross-check (>=10 dates) | `crosscheck.py` (`--check-n`, `--check-dates`) |
| Missing vs impossible values, reported separately | `loader.split_issues`, `report.data_quality_text` |
| Select month/season and regenerate | `--season/--month/--year`, `--interactive` |
| >=4 plots + text summary | `plots.py` (6 plots), `report.py` |
| >=5 edge/invalid tests | `tests/` (24 tests) |

## Design notes (good for the write-up)
- Rows with an *error* issue are excluded; rows with only a *warning* (humidity exactly 0) are kept.
  Missing values (blank/NA) are reported separately from impossible ones (out of range, non-numeric,
  cnt != casual+registered, date/weekday/month mismatch, duplicate date+hour).
- "Mean demand" = mean rentals per *recorded* hour-slot. Hours absent from hour.csv are not zeros.
- Cross-check compares the per-date sum of `cnt` in hour.csv with `cnt` in day.csv and flags days with
  fewer than 24 hourly rows. Rows excluded by validation can cause mismatches, so read the two sections together.
- Season labels are neutral ("Season 1-4"); the report prints the months each season actually covers
  because the UCI description of season numbers should be checked against the data rather than assumed.
- Temperature is UCI-normalised (value x 41 = degrees C), binned in 5-degree steps.
- Run on the real files and **re-read the generated summary**: the text is computed, but any
  interpretation you write in your report must come from your real results, not the demo's.

## Suggested team split
1. Dataset/setup: download, folder layout, `loader.py`, `records.py`.
2. Aggregation: `analysis.py`.
3. Visualization: `plots.py`, `report.py`.
4. Cross-validation/testing/docs: `crosscheck.py`, `tests/`, this README.
