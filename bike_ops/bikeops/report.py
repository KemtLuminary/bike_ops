"""Plain-text summary report."""
from __future__ import annotations

from .analysis import AnalysisResult
from .loader import split_issues
from .records import MONTH_LABELS, SEASON_LABELS, WEATHER_LABELS
from . import crosscheck as cc


def _hrs(hours):
    return ", ".join(f"{h:02d}:00" for h in hours) or "n/a"


def _issue_block(title, issues, limit=8):
    lines = [f"{title}: {len(issues)}"]
    for i in issues[:limit]:
        lines.append(f"  {i.file} line {i.line:<6} {i.field:<10} {i.kind:<13} {i.message}")
    if len(issues) > limit:
        lines.append(f"  ... and {len(issues) - limit} more")
    return lines


def data_quality_text(hour_load, day_load=None) -> str:
    L = ["DATA QUALITY", "============"]
    for name, ld in (("hour.csv", hour_load), ("day.csv", day_load)):
        if ld is None:
            continue
        miss, bad, sus = split_issues(ld.issues)
        L.append(f"{name}: {ld.n_rows} rows read, {len(ld.records)} valid, "
                 f"{ld.n_excluded} row(s) excluded")
        L += _issue_block("  Missing values", miss)
        L += _issue_block("  Impossible / invalid values", bad)
        L += _issue_block("  Suspicious (kept)", sus)
    return "\n".join(L)


def summary_text(res: AnalysisResult, hour_load=None, day_load=None, cross_rows=None,
                 cross_full=None) -> str:
    c = res.config
    L = ["BIKE-SHARING OPERATIONS SUMMARY", "===============================",
         f"Selection : {c.describe()}",
         f"Period    : {res.date_min} to {res.date_max}",
         f"Records   : {res.n_records:,} hourly rows, {res.total_rentals:,} rentals", ""]

    L += ["DEMAND PATTERNS", "---------------"]
    a = res.peaks["all"]

    means = ", ".join(f"{res.profiles['all'][h]:.0f}" for h in a)
    L.append(f"Peak hours (all days)   : {_hrs(a)}  [mean {means} rentals/h]")
    L.append(f"  weekday peaks         : {_hrs(res.peaks['weekday'])}")
    L.append(f"  weekend peaks         : {_hrs(res.peaks['weekend'])}")
    lo = res.lows["all"]
    L.append(f"Low-demand hours        : {_hrs(lo)}")
    L.append("Low-demand blocks       : " + (", ".join(f"{s:02d}:00-{e:02d}:59" for s, e in res.low_blocks) or "n/a"))
    wd, we = res.by_weekend["Weekday"], res.by_weekend["Weekend"]
    L.append(f"Weekday mean / weekend mean: {wd.mean:.1f} / {we.mean:.1f} rentals per hour")
    L.append("By season (mean rentals/h): " + "; ".join(
        f"{SEASON_LABELS[k]} {s.mean:.0f} (months {','.join(MONTH_LABELS[m-1] for m in res.season_months[k])})"
        for k, s in sorted(res.by_season.items())))
    L.append("By weather (mean rentals/h): " + "; ".join(
        f"{WEATHER_LABELS[k]} {s.mean:.0f} (n={s.n})" for k, s in sorted(res.by_weather.items())))
    L.append("")

    L += ["CASUAL vs REGISTERED", "--------------------"]
    r = res.riders
    for k in ("registered", "casual"):
        d = r[k]
        L.append(f"{k.capitalize():<11}: {d['total']:,} rentals ({d['share']:.1%}); "
                 f"weekend/weekday ratio {d['weekend_vs_weekday']:.2f}; "
                 f"rain/clear ratio {d['rain_vs_clear']:.2f}")
        L.append(f"{'':<13}weekday peaks {_hrs(d['peaks_weekday'])}; weekend peaks {_hrs(d['peaks_weekend'])}")
    corr = r["profile_correlation"]
    L.append("Correlation of hourly profiles: " + ("n/a" if corr is None else f"{corr:.2f}"))
    rg, cs = r["registered"], r["casual"]
    more_weekend = "casual" if cs["weekend_vs_weekday"] > rg["weekend_vs_weekday"] else "registered"
    L.append(f"Reading: {more_weekend} riders shift more of their riding to weekends "
             f"(weekend/weekday {cs['weekend_vs_weekday']:.2f} casual vs "
             f"{rg['weekend_vs_weekday']:.2f} registered); compare the peak hours above "
             "to see whether commute-style peaks belong to one group.")
    L.append("")

    if hour_load is not None:
        L += [data_quality_text(hour_load, day_load), ""]
    if cross_rows is not None:
        L += ["CROSS-CHECK: hourly totals vs day.csv", "-----------------------------------",
              cc.format_table(cross_rows)]
        if cross_full:
            L.append(f"All shared dates: {cross_full['dates_compared']} compared, "
                     f"{cross_full['mismatches']} mismatch(es), "
                     f"{cross_full['incomplete_days']} day(s) with <24 hourly rows.")
            L.append("Note: rows excluded by validation (see DATA QUALITY) can also cause mismatches.")
    return "\n".join(L) + "\n"
