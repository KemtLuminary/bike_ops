"""Aggregation: demand patterns, peaks, rider-type comparison (NumPy + dicts).

All "mean demand" numbers are mean rentals per recorded hour-slot, so hours that
are absent from hour.csv simply contribute no observation (they are not zeros).
"""
from __future__ import annotations

from dataclasses import dataclass, field

import numpy as np

from .records import AnalysisConfig, HourRecord


class EmptySelectionError(ValueError):
    """The chosen season/month/year contains no valid records."""


@dataclass(frozen=True)
class Stat:
    mean: float
    n: int
    total: int


def select(records: list[HourRecord], cfg: AnalysisConfig) -> list[HourRecord]:
    out = [r for r in records
           if (cfg.season is None or r.season == cfg.season)
           and (cfg.month is None or r.mnth == cfg.month)
           and (cfg.year is None or r.date.year == cfg.year)]
    if not out:
        raise EmptySelectionError(f"no records for selection: {cfg.describe()}")
    return out


def to_arrays(records: list[HourRecord]) -> dict[str, np.ndarray]:
    """Column-oriented view of the records."""
    cols = ["season", "mnth", "hr", "weekday", "workingday", "holiday",
            "weathersit", "temp", "hum", "windspeed", "casual", "registered", "cnt"]
    arr = {c: np.array([getattr(r, c) for r in records]) for c in cols}
    arr["weekend"] = np.isin(arr["weekday"], (0, 6))
    return arr


def group_stats(keys: np.ndarray, values: np.ndarray) -> dict[int, Stat]:
    """Group `values` by integer `keys` -> {key: Stat(mean, n, total)}."""
    if len(keys) == 0:
        return {}
    uniq, inv = np.unique(keys, return_inverse=True)
    sums = np.bincount(inv, weights=values)
    counts = np.bincount(inv)
    return {int(k): Stat(float(s / c), int(c), int(round(s)))
            for k, s, c in zip(uniq, sums, counts)}


def hourly_profile(hr: np.ndarray, values: np.ndarray) -> np.ndarray:
    """Mean of `values` for each hour 0-23 (NaN where there is no data)."""
    prof = np.full(24, np.nan)
    for h, st in group_stats(hr, values).items():
        prof[h] = st.mean
    return prof


def peak_hours(profile: np.ndarray, n: int = 3, frac: float | None = None) -> list[int]:
    """Peak hours, highest demand first.  `frac` (if given) overrides `n`."""
    valid = np.flatnonzero(~np.isnan(profile))
    if valid.size == 0:
        return []
    if frac is not None:
        keep = valid[profile[valid] >= frac * np.nanmax(profile)]
        return [int(h) for h in keep[np.argsort(-profile[keep], kind="stable")]]
    order = valid[np.argsort(-profile[valid], kind="stable")]
    return [int(h) for h in order[:n]]


def low_hours(profile: np.ndarray, n: int = 3, frac: float | None = None) -> list[int]:
    """Low-demand hours, lowest first.  `frac`: mean <= frac * max."""
    valid = np.flatnonzero(~np.isnan(profile))
    if valid.size == 0:
        return []
    if frac is not None:
        keep = valid[profile[valid] <= frac * np.nanmax(profile)]
        return [int(h) for h in keep[np.argsort(profile[keep], kind="stable")]]
    order = valid[np.argsort(profile[valid], kind="stable")]
    return [int(h) for h in order[:n]]


def contiguous_blocks(hours: list[int]) -> list[tuple[int, int]]:
    """[0,1,2,5,6] -> [(0,2),(5,6)] (inclusive start/end hours)."""
    blocks: list[tuple[int, int]] = []
    for h in sorted(set(hours)):
        if blocks and h == blocks[-1][1] + 1:
            blocks[-1] = (blocks[-1][0], h)
        else:
            blocks.append((h, h))
    return blocks


def _corr(a: np.ndarray, b: np.ndarray) -> float | None:
    ok = ~np.isnan(a) & ~np.isnan(b)
    if ok.sum() < 3 or np.std(a[ok]) == 0 or np.std(b[ok]) == 0:
        return None
    return float(np.corrcoef(a[ok], b[ok])[0, 1])


@dataclass
class AnalysisResult:
    config: AnalysisConfig
    n_records: int
    date_min: object
    date_max: object
    total_rentals: int
    profiles: dict[str, np.ndarray]                 # name -> 24-vector
    weekday_hour: np.ndarray                        # 7 x 24 mean cnt (Sunday first)
    by_season: dict[int, Stat]
    by_weather: dict[int, Stat]
    by_month: dict[int, Stat]
    by_weekend: dict[str, Stat]
    weather_by_type: dict[int, dict[str, float]]    # weathersit -> casual/registered mean
    temp_bins: list[tuple[float, float, Stat]]      # (lo C, hi C, stat) 5-degree bins
    season_months: dict[int, list[int]]
    peaks: dict[str, list[int]]
    lows: dict[str, list[int]]
    low_blocks: list[tuple[int, int]]
    riders: dict = field(default_factory=dict)


def analyze(records: list[HourRecord], cfg: AnalysisConfig | None = None) -> AnalysisResult:
    cfg = cfg or AnalysisConfig()
    sel = select(records, cfg)
    a = to_arrays(sel)
    hr, cnt, cas, reg = a["hr"], a["cnt"], a["casual"], a["registered"]
    wk, we = ~a["weekend"], a["weekend"]

    profiles = {
        "all": hourly_profile(hr, cnt),
        "weekday": hourly_profile(hr[wk], cnt[wk]),
        "weekend": hourly_profile(hr[we], cnt[we]),
        "casual": hourly_profile(hr, cas),
        "registered": hourly_profile(hr, reg),
        "casual_weekday": hourly_profile(hr[wk], cas[wk]),
        "casual_weekend": hourly_profile(hr[we], cas[we]),
        "registered_weekday": hourly_profile(hr[wk], reg[wk]),
        "registered_weekend": hourly_profile(hr[we], reg[we]),
    }

    weekday_hour = np.full((7, 24), np.nan)
    for d in range(7):
        m = a["weekday"] == d
        weekday_hour[d] = hourly_profile(hr[m], cnt[m])

    weather_by_type = {}
    for w in np.unique(a["weathersit"]):
        m = a["weathersit"] == w
        weather_by_type[int(w)] = {"casual": float(cas[m].mean()),
                                   "registered": float(reg[m].mean())}

    temp_c = a["temp"] * 41.0        # UCI normalises temperature by 41 degC
    bin_idx = np.floor(temp_c / 5).astype(int)
    temp_bins = [(5.0 * k, 5.0 * (k + 1), st)
                 for k, st in sorted(group_stats(bin_idx, cnt).items())]

    season_months = {int(s): sorted({int(m) for m in a["mnth"][a["season"] == s]})
                     for s in np.unique(a["season"])}

    peaks = {k: peak_hours(p, cfg.peak_n, cfg.peak_frac) for k, p in profiles.items()}
    lows = {k: low_hours(p, cfg.low_n, cfg.low_frac) for k, p in profiles.items()}

    res = AnalysisResult(
        config=cfg, n_records=len(sel),
        date_min=min(r.date for r in sel), date_max=max(r.date for r in sel),
        total_rentals=int(cnt.sum()), profiles=profiles, weekday_hour=weekday_hour,
        by_season=group_stats(a["season"], cnt), by_weather=group_stats(a["weathersit"], cnt),
        by_month=group_stats(a["mnth"], cnt),
        by_weekend={"Weekday": Stat(float(cnt[wk].mean()), int(wk.sum()), int(cnt[wk].sum()))
                    if wk.any() else Stat(float("nan"), 0, 0),
                    "Weekend": Stat(float(cnt[we].mean()), int(we.sum()), int(cnt[we].sum()))
                    if we.any() else Stat(float("nan"), 0, 0)},
        weather_by_type=weather_by_type, temp_bins=temp_bins,
        season_months=season_months, peaks=peaks, lows=lows,
        low_blocks=contiguous_blocks(lows["all"]),
    )
    res.riders = compare_riders(a, profiles)
    return res


def compare_riders(a: dict[str, np.ndarray], profiles: dict[str, np.ndarray]) -> dict:
    """Casual vs registered: volume, shape, weekday/weekend and weather response.

    Nothing here assumes the two groups behave alike; each metric is computed
    per group and the differences are reported.
    """
    out = {}
    total = int(a["cnt"].sum())
    wk, we = ~a["weekend"], a["weekend"]
    for kind in ("casual", "registered"):
        v = a[kind]
        mean_wk = float(v[wk].mean()) if wk.any() else float("nan")
        mean_we = float(v[we].mean()) if we.any() else float("nan")
        # share of the day's riding done in the busiest 3 hours (how "peaky")
        prof = profiles[kind]
        top3 = np.sort(prof[~np.isnan(prof)])[::-1][:3].sum() / np.nansum(prof)
        # response to weather: mean on clear (1) vs rainy (3) hours
        clear = float(v[a["weathersit"] == 1].mean()) if (a["weathersit"] == 1).any() else float("nan")
        rain = float(v[a["weathersit"] >= 3].mean()) if (a["weathersit"] >= 3).any() else float("nan")
        out[kind] = {
            "total": int(v.sum()),
            "share": float(v.sum() / total) if total else float("nan"),
            "mean_per_hour": float(v.mean()),
            "weekend_vs_weekday": mean_we / mean_wk if mean_wk else float("nan"),
            "top3_hour_share": float(top3),
            "rain_vs_clear": rain / clear if clear else float("nan"),
            "peaks_weekday": peak_hours(profiles[f"{kind}_weekday"], 2),
            "peaks_weekend": peak_hours(profiles[f"{kind}_weekend"], 2),
        }
    out["profile_correlation"] = _corr(profiles["casual"], profiles["registered"])
    return out
