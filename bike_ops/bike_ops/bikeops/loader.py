"""CSV loading and validation for hour.csv / day.csv.

Rows with an 'error' issue are excluded from the returned records; rows with
only 'warning' issues are kept.  Missing values are tagged kind='missing' so
they can be reported separately from impossible values.
"""
from __future__ import annotations

import csv
import datetime as dt
import math
from dataclasses import dataclass
from pathlib import Path

from .records import DayRecord, HourRecord, Issue

MISSING_TOKENS = {"", "na", "n/a", "nan", "null", "none", "?"}

# name -> (min, max); None = unbounded
INT_FIELDS = {
    "instant": (1, None), "season": (1, 4), "yr": (0, 1), "mnth": (1, 12),
    "hr": (0, 23), "holiday": (0, 1), "weekday": (0, 6), "workingday": (0, 1),
    "weathersit": (1, 4), "casual": (0, None), "registered": (0, None),
    "cnt": (0, None),
}
FLOAT_FIELDS = {"temp": (0.0, 1.0), "atemp": (0.0, 1.0),
                "hum": (0.0, 1.0), "windspeed": (0.0, 1.0)}

HOUR_COLUMNS = ["instant", "dteday", "season", "yr", "mnth", "hr", "holiday",
                "weekday", "workingday", "weathersit", "temp", "atemp", "hum",
                "windspeed", "casual", "registered", "cnt"]
DAY_COLUMNS = [c for c in HOUR_COLUMNS if c != "hr"]
BASE_YEAR = 2011  # yr == 0 means 2011 in the UCI data


class SchemaError(ValueError):
    """The file is empty or lacks required columns."""


@dataclass
class LoadResult:
    records: list
    issues: list[Issue]
    n_rows: int           # data rows read (excluding header)

    @property
    def n_excluded(self) -> int:
        return len({i.line for i in self.issues if i.severity == "error"})


def _parse_number(raw, name, spec, as_int):
    """Return (value, kind, message); kind is None on success."""
    if raw is None:
        return None, "missing", "column absent in this row (short row)"
    text = raw.strip()
    if text.lower() in MISSING_TOKENS:
        return None, "missing", "empty / NA value"
    try:
        x = float(text)
    except ValueError:
        return None, "invalid_type", f"not a number: {text!r}"
    if not math.isfinite(x):
        return None, "invalid_type", f"non-finite number: {text!r}"
    if as_int and not x.is_integer():
        return None, "invalid_type", f"expected an integer, got {text!r}"
    lo, hi = spec
    if (lo is not None and x < lo) or (hi is not None and x > hi):
        return None, "out_of_range", f"{x:g} outside allowed range [{lo}, {hi}]"
    return (int(x) if as_int else x), None, ""


def _parse_row(row, line, fname, columns):
    """Validate one CSV row -> (values dict | None, issues)."""
    issues: list[Issue] = []
    vals: dict = {}

    def add(field, kind, msg, severity="error"):
        issues.append(Issue(fname, line, field, kind, severity, msg))

    for col in columns:
        if col == "dteday":
            raw = row.get(col)
            if raw is None or raw.strip().lower() in MISSING_TOKENS:
                add(col, "missing", "empty / NA date")
                continue
            try:
                vals[col] = dt.date.fromisoformat(raw.strip())
            except ValueError:
                add(col, "invalid_type", f"not an ISO date (YYYY-MM-DD): {raw!r}")
            continue
        if col in INT_FIELDS:
            v, kind, msg = _parse_number(row.get(col), col, INT_FIELDS[col], True)
        else:
            v, kind, msg = _parse_number(row.get(col), col, FLOAT_FIELDS[col], False)
        if kind:
            add(col, kind, msg)
        else:
            vals[col] = v

    if issues:                       # cannot run consistency checks on bad fields
        return None, issues

    d = vals["dteday"]
    if vals["cnt"] != vals["casual"] + vals["registered"]:
        add("cnt", "inconsistent",
            f"cnt={vals['cnt']} != casual+registered={vals['casual'] + vals['registered']}")
    if vals["mnth"] != d.month:
        add("mnth", "inconsistent", f"mnth={vals['mnth']} but date is {d}")
    if vals["yr"] != d.year - BASE_YEAR:
        add("yr", "inconsistent", f"yr={vals['yr']} but date is {d}")
    if vals["weekday"] != d.isoweekday() % 7:      # UCI: Sunday = 0
        add("weekday", "inconsistent", f"weekday={vals['weekday']} but {d} differs")
    if vals["hum"] == 0.0:
        add("hum", "suspicious", "humidity of exactly 0 is physically implausible "
            "(row kept)", severity="warning")
    if any(i.severity == "error" for i in issues):
        return None, issues
    return vals, issues


def _load(path, columns, build, key_fields):
    path = Path(path)
    fname = path.name
    records, issues, seen = [], [], set()
    n_rows = 0
    with path.open(newline="", encoding="utf-8-sig") as fh:
        reader = csv.DictReader(fh)
        if reader.fieldnames is None:
            raise SchemaError(f"{fname}: file is empty")
        header = [h.strip() for h in reader.fieldnames]
        reader.fieldnames = header
        absent = [c for c in columns if c not in header]
        if absent:
            raise SchemaError(f"{fname}: missing required column(s): {', '.join(absent)}")
        for row in reader:
            n_rows += 1
            line = reader.line_num
            vals, row_issues = _parse_row(row, line, fname, columns)
            issues.extend(row_issues)
            if vals is None:
                continue
            key = tuple(vals[k] for k in key_fields)
            if key in seen:
                issues.append(Issue(fname, line, "+".join(key_fields), "duplicate",
                                    "error", f"duplicate record for {key}"))
                continue
            seen.add(key)
            records.append(build(**{c: vals[c] for c in columns}))
    return LoadResult(records, issues, n_rows)


def _hour_build(dteday, **kw):
    return HourRecord(date=dteday, **kw)


def _day_build(dteday, **kw):
    return DayRecord(date=dteday, **kw)


def load_hours(path) -> LoadResult:
    """Load and validate hour.csv."""
    return _load(path, HOUR_COLUMNS, _hour_build, ("dteday", "hr"))


def load_days(path) -> LoadResult:
    """Load and validate day.csv."""
    return _load(path, DAY_COLUMNS, _day_build, ("dteday",))


def split_issues(issues):
    """Group issues for separate reporting: (missing, impossible, suspicious)."""
    missing = [i for i in issues if i.kind == "missing"]
    suspicious = [i for i in issues if i.kind == "suspicious"]
    impossible = [i for i in issues if i.kind not in ("missing", "suspicious")]
    return missing, impossible, suspicious
