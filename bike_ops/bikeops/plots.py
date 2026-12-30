"""Matplotlib figures (static PNGs).  Colours: validated reference palette."""
from __future__ import annotations

from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
from matplotlib.colors import LinearSegmentedColormap

from .analysis import AnalysisResult
from .records import MONTH_LABELS, SEASON_LABELS, WEATHER_LABELS, WEEKDAY_LABELS

BLUE, ORANGE, AQUA = "#257de0", "#f47230", "#00b894"
INK, MUTED, GRID = "#191919", "#666666", "#e3e3e3"
SEQ = LinearSegmentedColormap.from_list("seq_blue", ["#eaf2fc", "#257de0", "#0b2f5c"])


def _style(ax):
    ax.set_facecolor("white")
    for s in ("top", "right"):
        ax.spines[s].set_visible(False)
    for s in ("left", "bottom"):
        ax.spines[s].set_color("#bbbbbb")
    ax.tick_params(colors=MUTED, labelsize=9)
    ax.yaxis.grid(True, color=GRID, linewidth=0.8)
    ax.set_axisbelow(True)
    ax.xaxis.label.set_color(MUTED)
    ax.yaxis.label.set_color(MUTED)
    ax.title.set_color(INK)


def _fig(w=9, h=4.8, **kw):
    fig, ax = plt.subplots(figsize=(w, h), facecolor="white", **kw)
    for a in np.atleast_1d(ax):
        _style(a)
    return fig, ax


def _title(fig, res: AnalysisResult, text):
    fig.text(0.01, 0.975, text, fontsize=12, fontweight="bold", color=INK, ha="left", va="top")
    fig.text(0.01, 0.915, f"Selection: {res.config.describe()}  |  {res.n_records:,} hourly records",
             fontsize=9, color=MUTED, ha="left")


def _save(fig, path):
    fig.tight_layout(rect=(0, 0, 1, 0.89))
    fig.savefig(path, dpi=130, facecolor="white")
    plt.close(fig)
    return path


def _bars(ax, labels, vals, ns=None, color=BLUE):
    x = np.arange(len(labels))
    ax.bar(x, vals, color=color, width=0.6)
    ax.set_xticks(x, labels)
    for xi, v in zip(x, vals):
        ax.text(xi, v, f"{v:.0f}", ha="center", va="bottom", fontsize=9, color=INK)
    ax.set_ylabel("Mean rentals per hour")
    ax.set_ylim(0, max(vals) * 1.15 if len(vals) else 1)


def plot_hourly(res, path):
    fig, ax = _fig()
    h = np.arange(24)
    for h0 in res.peaks["all"]:
        ax.axvspan(h0 - 0.5, h0 + 0.5, color="#f2a600", alpha=0.18, lw=0)
    for key, label, col in (("all", "All days", INK), ("weekday", "Weekday", BLUE),
                            ("weekend", "Weekend", ORANGE)):
        p = res.profiles[key]
        ax.plot(h, p, color=col, lw=2, label=label, marker="o", ms=3)
    ax.set_xticks(range(0, 24, 2))
    ax.set_xlabel("Hour of day")
    ax.set_ylabel("Mean rentals per hour")
    ax.legend(frameon=False, loc="upper left")
    ax.set_title("Hourly demand (shaded = configured peak hours)", fontsize=10, loc="left")
    _title(fig, res, "Demand by hour of day")
    return _save(fig, path)


def plot_riders(res, path):
    fig, axes = _fig(11, 4.8, ncols=2)
    h = np.arange(24)
    reg, cas = res.profiles["registered"], res.profiles["casual"]
    ax = axes[0]
    ax.plot(h, reg, color=BLUE, lw=2, label="Registered")
    ax.plot(h, cas, color=ORANGE, lw=2, label="Casual")
    ax.set_xticks(range(0, 24, 3))
    ax.set_xlabel("Hour of day"); ax.set_ylabel("Mean rentals per hour")
    ax.legend(frameon=False); ax.set_title("Hourly profile by rider type", fontsize=10, loc="left")
    ax = axes[1]
    for kind, col, lab in (("registered", BLUE, "Registered"), ("casual", ORANGE, "Casual")):
        for part, ls in (("weekday", "-"), ("weekend", "--")):
            ax.plot(h, res.profiles[f"{kind}_{part}"], color=col, lw=2, ls=ls,
                    label=f"{lab} {part}")
    ax.set_xticks(range(0, 24, 3)); ax.set_xlabel("Hour of day")
    ax.legend(frameon=False, fontsize=8); ax.set_title("Weekday (solid) vs weekend (dashed)",
                                                     fontsize=10, loc="left")
    _title(fig, res, "Casual vs registered riders")
    return _save(fig, path)


def plot_weather_season(res, path):
    fig, axes = _fig(11, 4.8, ncols=2)
    w = sorted(res.by_weather)
    _bars(axes[0], [WEATHER_LABELS[k].replace(" / ", "/\n") for k in w],
          [res.by_weather[k].mean for k in w])
    axes[0].set_title("By weather situation", fontsize=10, loc="left")
    s = sorted(res.by_season)
    _bars(axes[1], [SEASON_LABELS[k] for k in s], [res.by_season[k].mean for k in s])
    axes[1].set_title("By season", fontsize=10, loc="left")
    _title(fig, res, "Weather and season effects")
    return _save(fig, path)


def plot_heatmap(res, path):
    fig, ax = _fig(10, 4.6)
    ax.grid(False)
    im = ax.imshow(res.weekday_hour, aspect="auto", cmap=SEQ, origin="upper")
    ax.set_yticks(range(7), WEEKDAY_LABELS)
    ax.set_xticks(range(0, 24, 2))
    ax.set_xlabel("Hour of day")
    cb = fig.colorbar(im, ax=ax, pad=0.01)
    cb.set_label("Mean rentals per hour", color=MUTED)
    cb.ax.tick_params(colors=MUTED, labelsize=8)
    for s in ax.spines.values():
        s.set_visible(False)
    _title(fig, res, "Weekday x hour demand")
    return _save(fig, path)


def plot_temperature(res, path):
    fig, ax = _fig()
    lab = [f"{lo:.0f}-{hi:.0f}" for lo, hi, _ in res.temp_bins]
    _bars(ax, lab, [st.mean for *_, st in res.temp_bins])
    ax.set_xlabel("Temperature bin (degrees C; UCI value x 41)")
    for i, (*_, st) in enumerate(res.temp_bins):
        ax.text(i, 0, f"n={st.n}", ha="center", va="bottom", fontsize=7, color="white")
    ax.set_title("Mean demand per temperature bin", fontsize=10, loc="left")
    _title(fig, res, "Temperature effect")
    return _save(fig, path)


def plot_months(res, path):
    fig, ax = _fig()
    m = sorted(res.by_month)
    _bars(ax, [MONTH_LABELS[k - 1] for k in m], [res.by_month[k].mean for k in m], color=AQUA)
    ax.set_title("Mean demand per month", fontsize=10, loc="left")
    _title(fig, res, "Monthly demand")
    return _save(fig, path)


def make_all(res: AnalysisResult, outdir) -> list[Path]:
    out = Path(outdir)
    out.mkdir(parents=True, exist_ok=True)
    return [Path(f(res, out / name)) for f, name in (
        (plot_hourly, "1_hourly_demand.png"),
        (plot_riders, "2_casual_vs_registered.png"),
        (plot_weather_season, "3_weather_and_season.png"),
        (plot_heatmap, "4_weekday_hour_heatmap.png"),
        (plot_temperature, "5_temperature.png"),
        (plot_months, "6_monthly.png"))]
