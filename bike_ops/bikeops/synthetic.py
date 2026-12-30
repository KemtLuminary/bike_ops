"""Synthetic stand-in data with the same schema as the UCI files.

ONLY for demos and tests: the numbers are simulated, not real rentals.
"""
from __future__ import annotations

import csv
import datetime as dt
from pathlib import Path

import numpy as np

from .loader import DAY_COLUMNS, HOUR_COLUMNS


def season_of(d: dt.date) -> int:
    md = (d.month, d.day)
    if md >= (12, 21) or md < (3, 21):
        return 1
    if md < (6, 21):
        return 2
    return 3 if md < (9, 23) else 4


def generate(outdir, seed=0, n_days=731, drop_frac=0.01, dirty=False, corrupt_days=0):
    """Write hour.csv and day.csv into outdir; returns (hour_path, day_path)."""
    rng = np.random.default_rng(seed)
    out = Path(outdir)
    out.mkdir(parents=True, exist_ok=True)
    start = dt.date(2011, 1, 1)
    hours, days = [], {}
    instant = 0
    for k in range(n_days):
        d = start + dt.timedelta(days=k)
        wd = d.isoweekday() % 7
        holiday = int(rng.random() < 0.02)
        working = int(wd not in (0, 6) and not holiday)
        season = season_of(d)
        doy = d.timetuple().tm_yday
        base_t = 0.5 - 0.3 * np.cos(2 * np.pi * (doy - 20) / 365)
        weather = int(rng.choice([1, 2, 3, 4], p=[0.66, 0.26, 0.075, 0.005]))
        growth = 1.0 + 0.6 * (k / n_days)
        for hr in range(24):
            if rng.random() < drop_frac:
                continue
            instant += 1
            if working:
                reg_shape = 0.15 + 2.2 * np.exp(-0.5 * ((hr - 8) / 1.3) ** 2) \
                    + 2.0 * np.exp(-0.5 * ((hr - 17.5) / 1.6) ** 2) + 0.6 * np.exp(-0.5 * ((hr - 12.5) / 2.5) ** 2)
                cas_shape = 0.08 + 0.35 * np.exp(-0.5 * ((hr - 14) / 3.5) ** 2)
            else:
                reg_shape = 0.1 + 0.9 * np.exp(-0.5 * ((hr - 13) / 3.8) ** 2)
                cas_shape = 0.1 + 1.3 * np.exp(-0.5 * ((hr - 14) / 3.5) ** 2)
            night = 0.15 if hr < 5 else 1.0
            wx = {1: 1.0, 2: 0.85, 3: 0.45, 4: 0.15}[weather]
            tf = 0.35 + 1.3 * base_t
            reg = rng.poisson(max(reg_shape * 90 * night * wx * tf * growth, 0.01))
            cas = rng.poisson(max(cas_shape * 70 * night * wx * tf * growth * (1.3 if not working else 1), 0.01))
            temp = float(np.clip(base_t + rng.normal(0, 0.05), 0.02, 1))
            hum = float(np.clip(0.65 + rng.normal(0, 0.15), 0.1, 1))
            wind = float(np.clip(abs(rng.normal(0.2, 0.1)), 0, 1))
            hours.append([instant, d.isoformat(), season, d.year - 2011, d.month, hr, holiday,
                          wd, working, weather, round(temp, 2), round(temp - 0.02, 4),
                          round(hum, 2), round(wind, 4), int(cas), int(reg), int(cas + reg)])
        day_rows = [h for h in hours if h[1] == d.isoformat()]
        if day_rows:
            days[d] = [k + 1, d.isoformat(), season, d.year - 2011, d.month, holiday, wd, working,
                       weather, round(base_t, 2), round(base_t - 0.02, 4), 0.65, 0.2,
                       sum(h[14] for h in day_rows), sum(h[15] for h in day_rows),
                       sum(h[16] for h in day_rows)]

    if dirty:   # inject a few bad rows so the validation report has something to show
        hours[10][14] = ""                       # blank casual
        hours[25][5] = 25                        # impossible hour
        hours[40][16] = hours[40][16] + 7        # cnt != casual+registered
        hours[55][10] = 1.7                      # temp out of range
        hours[70][12] = 0.0                      # humidity exactly 0 (warning)
        hours[90][15] = "abc"                    # non-numeric
    if corrupt_days:
        for key in list(days)[100:100 + corrupt_days * 50:50]:
            days[key][-1] += 13                  # break daily total (keep cnt = casual+registered)
            days[key][-2] += 13

    hp, dp = out / "hour.csv", out / "day.csv"
    with hp.open("w", newline="") as fh:
        w = csv.writer(fh); w.writerow(HOUR_COLUMNS); w.writerows(hours)
    with dp.open("w", newline="") as fh:
        w = csv.writer(fh); w.writerow(DAY_COLUMNS); w.writerows(days.values())
    return hp, dp
