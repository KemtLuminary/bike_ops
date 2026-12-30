"""Command-line interface: load -> analyse -> plot -> report."""
from __future__ import annotations

import argparse
import datetime as dt
import sys
from pathlib import Path

from . import crosscheck as cc
from . import plots, report, synthetic
from .analysis import EmptySelectionError, analyze
from .loader import SchemaError, load_days, load_hours
from .records import AnalysisConfig


def build_parser():
    p = argparse.ArgumentParser(prog="bikeops", description="Bike-sharing operations dashboard")
    p.add_argument("--data-dir", type=Path, help="folder containing hour.csv and day.csv")
    p.add_argument("--demo", action="store_true",
                   help="use SYNTHETIC demo data (same schema) instead of the UCI files")
    p.add_argument("--out", type=Path, default=Path("output"), help="output folder")
    p.add_argument("--season", type=int, help="1-4")
    p.add_argument("--month", type=int, help="1-12")
    p.add_argument("--year", type=int, help="calendar year, e.g. 2011")
    p.add_argument("--peak-n", type=int, default=3, help="number of peak hours")
    p.add_argument("--peak-frac", type=float, help="peak = mean >= frac * max (overrides --peak-n)")
    p.add_argument("--low-n", type=int, default=3)
    p.add_argument("--low-frac", type=float, help="low = mean <= frac * max (overrides --low-n)")
    p.add_argument("--check-n", type=int, default=10, help="dates in the cross-check table")
    p.add_argument("--check-dates", help="comma-separated YYYY-MM-DD dates to cross-check")
    p.add_argument("--interactive", action="store_true", help="menu to change season/month and regenerate")
    return p


def run(hour_load, day_load, cfg, out, check_n=10, check_dates=None):
    """Run one full analysis and write plots + summary.  Returns summary text."""
    res = analyze(hour_load.records, cfg)
    rows = cc.crosscheck(hour_load.records, day_load.records, check_dates, check_n)
    text = report.summary_text(res, hour_load, day_load, rows,
                               cc.full_summary(hour_load.records, day_load.records))
    out.mkdir(parents=True, exist_ok=True)
    plots.make_all(res, out)
    cc.write_csv(rows, out / "crosscheck.csv")
    (out / "summary.txt").write_text(text, encoding="utf-8")
    return text


def _ask(prompt):
    v = input(prompt).strip()
    return int(v) if v else None


def interactive(hour_load, day_load, base_cfg, out, check_n):
    print("Interactive mode. Leave a field blank for 'all'. Type q to quit.")
    cfg = base_cfg
    while True:
        try:
            s = input("Season (1-4, blank=all, q=quit): ").strip()
            if s.lower() == "q":
                return
            season = int(s) if s else None
            m = input("Month (1-12, blank=all): ").strip()
            month = int(m) if m else None
            cfg = AnalysisConfig(season=season, month=month, year=base_cfg.year,
                                 peak_n=base_cfg.peak_n, peak_frac=base_cfg.peak_frac,
                                 low_n=base_cfg.low_n, low_frac=base_cfg.low_frac)
            print(run(hour_load, day_load, cfg, out, check_n))
            print(f"(plots regenerated in {out})\n")
        except (ValueError, EmptySelectionError) as e:
            print(f"Invalid selection: {e}\n")
        except EOFError:
            return


def main(argv=None) -> int:
    args = build_parser().parse_args(argv)
    try:
        if args.demo:
            data_dir = args.out / "demo_data"
            synthetic.generate(data_dir, dirty=True)
            print("NOTE: using SYNTHETIC demo data - results are not real rentals.\n")
        elif args.data_dir:
            data_dir = args.data_dir
        else:
            print("error: give --data-dir <folder with hour.csv/day.csv> or --demo", file=sys.stderr)
            return 2
        hour_load = load_hours(data_dir / "hour.csv")
        day_load = load_days(data_dir / "day.csv")
        cfg = AnalysisConfig(season=args.season, month=args.month, year=args.year,
                             peak_n=args.peak_n, peak_frac=args.peak_frac,
                             low_n=args.low_n, low_frac=args.low_frac)
        dates = None
        if args.check_dates:
            dates = [dt.date.fromisoformat(s.strip()) for s in args.check_dates.split(",")]
        if args.interactive:
            interactive(hour_load, day_load, cfg, args.out, args.check_n)
        else:
            print(run(hour_load, day_load, cfg, args.out, args.check_n, dates))
            print(f"Plots, summary.txt and crosscheck.csv written to {args.out}/")
        return 0
    except (FileNotFoundError, SchemaError, EmptySelectionError, ValueError) as e:
        print(f"error: {e}", file=sys.stderr)
        return 2
