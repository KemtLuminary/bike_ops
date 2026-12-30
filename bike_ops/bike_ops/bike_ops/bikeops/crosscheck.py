"""Cross-check hourly totals against day.csv."""
from __future__ import annotations

import csv
import datetime as dt
from collections import defaultdict
from dataclasses import dataclass

import numpy as np


@dataclass(frozen=True)
class CrossRow:
    date: dt.date
    hours_present: int | None
    hourly_total: int | None
    daily_total: int | None
    status: str

    @property
    def diff(self) -> int | None:
        if self.hourly_total is None or self.daily_total is None:
            return None
        return self.hourly_total - self.daily_total


def hourly_totals(hours) -> dict[dt.date, tuple[int, int]]:
    """{date: (sum of cnt, number of hourly rows)}"""
    tot: dict[dt.date, list[int]] = defaultdict(lambda: [0, 0])
    for r in hours:
        t = tot[r.date]
        t[0] += r.cnt
        t[1] += 1
    return {d: (v[0], v[1]) for d, v in tot.items()}


def choose_dates(candidates: list[dt.date], n: int = 10) -> list[dt.date]:
    """n dates evenly spread over the sorted candidates (deterministic)."""
    cand = sorted(set(candidates))
    if n < 1:
        raise ValueError("n must be >= 1")
    if len(cand) <= n:
        return cand
    idx = np.linspace(0, len(cand) - 1, n).round().astype(int)
    return [cand[i] for i in sorted(set(idx.tolist()))]


def _status(hourly, daily, n_hours) -> str:
    if hourly is None:
        return "NOT IN HOURLY FILE"
    if daily is None:
        return "NOT IN DAILY FILE"
    if hourly != daily:
        return "MISMATCH"
    return "OK" if n_hours == 24 else f"OK (only {n_hours}/24 hours present)"


def crosscheck(hours, days, dates: list[dt.date] | None = None, n: int = 10) -> list[CrossRow]:
    """Compare per-date hourly sums with day.csv.

    `dates=None` picks `n` evenly spread dates present in both files.
    """
    htot = hourly_totals(hours)
    dtot = {d.date: d.cnt for d in days}
    if dates is None:
        dates = choose_dates([d for d in htot if d in dtot], n)
    rows = []
    for d in dates:
        h = htot.get(d)
        hv, nh = (h if h else (None, None))
        dv = dtot.get(d)
        rows.append(CrossRow(d, nh, hv, dv, _status(hv, dv, nh)))
    return rows


def full_summary(hours, days) -> dict:
    """Check every date that appears in both files."""
    htot = hourly_totals(hours)
    dtot = {d.date: d.cnt for d in days}
    common = sorted(set(htot) & set(dtot))
    bad = [d for d in common if htot[d][0] != dtot[d]]
    return {"dates_compared": len(common), "mismatches": len(bad),
            "mismatch_dates": bad[:10],
            "only_in_hourly": len(set(htot) - set(dtot)),
            "only_in_daily": len(set(dtot) - set(htot)),
            "incomplete_days": sum(1 for d in common if htot[d][1] < 24)}


def format_table(rows: list[CrossRow]) -> str:
    head = f"{'date':<12}{'hours':>6}{'hourly sum':>12}{'daily cnt':>11}{'diff':>7}  status"
    lines = [head, "-" * len(head)]
    for r in rows:
        f = lambda v: "-" if v is None else str(v)
        lines.append(f"{r.date.isoformat():<12}{f(r.hours_present):>6}{f(r.hourly_total):>12}"
                     f"{f(r.daily_total):>11}{f(r.diff):>7}  {r.status}")
    return "\n".join(lines)


def write_csv(rows: list[CrossRow], path) -> None:
    with open(path, "w", newline="") as fh:
        w = csv.writer(fh)
        w.writerow(["date", "hours_present", "hourly_total", "daily_total", "diff", "status"])
        for r in rows:
            w.writerow([r.date, r.hours_present, r.hourly_total, r.daily_total, r.diff, r.status])
