"""Record classes, configuration and label constants."""
from __future__ import annotations

import datetime as dt
from dataclasses import dataclass

# The UCI documentation labels season 1 as "spring", but in the data season 1
# starts on Jan 1.  We therefore use neutral labels and let the report print
# which months each season actually covers.
SEASON_LABELS = {1: "Season 1", 2: "Season 2", 3: "Season 3", 4: "Season 4"}
WEATHER_LABELS = {
    1: "Clear / few clouds",
    2: "Mist / cloudy",
    3: "Light snow / rain",
    4: "Heavy rain / snow",
}
WEEKDAY_LABELS = ["Sun", "Mon", "Tue", "Wed", "Thu", "Fri", "Sat"]  # UCI: 0 = Sunday
MONTH_LABELS = ["Jan", "Feb", "Mar", "Apr", "May", "Jun",
                "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"]


@dataclass(frozen=True, slots=True)
class HourRecord:
    """One validated row of hour.csv."""
    instant: int
    date: dt.date
    season: int
    yr: int
    mnth: int
    hr: int
    holiday: int
    weekday: int
    workingday: int
    weathersit: int
    temp: float
    atemp: float
    hum: float
    windspeed: float
    casual: int
    registered: int
    cnt: int

    @property
    def is_weekend(self) -> bool:
        return self.weekday in (0, 6)


@dataclass(frozen=True, slots=True)
class DayRecord:
    """One validated row of day.csv (used only for cross-checking)."""
    instant: int
    date: dt.date
    season: int
    yr: int
    mnth: int
    holiday: int
    weekday: int
    workingday: int
    weathersit: int
    temp: float
    atemp: float
    hum: float
    windspeed: float
    casual: int
    registered: int
    cnt: int


@dataclass(frozen=True, slots=True)
class Issue:
    """A data-quality finding.

    kind: missing | invalid_type | out_of_range | inconsistent | duplicate | suspicious
    severity: 'error' (row excluded from analysis) or 'warning' (row kept)
    """
    file: str
    line: int          # 1-based line number in the CSV file (header = line 1)
    field: str
    kind: str
    severity: str
    message: str


@dataclass(frozen=True)
class AnalysisConfig:
    """User-adjustable analysis settings."""
    season: int | None = None       # 1-4
    month: int | None = None        # 1-12
    year: int | None = None         # calendar year, e.g. 2011 / 2012
    peak_n: int = 3                 # number of peak hours ...
    peak_frac: float | None = None  # ... or: hours with mean >= frac * max
    low_n: int = 3
    low_frac: float | None = None   # hours with mean <= frac * max

    def __post_init__(self):
        if self.season is not None and self.season not in (1, 2, 3, 4):
            raise ValueError(f"season must be 1-4, got {self.season!r}")
        if self.month is not None and not 1 <= self.month <= 12:
            raise ValueError(f"month must be 1-12, got {self.month!r}")
        if self.peak_n < 1 or self.low_n < 1:
            raise ValueError("peak_n and low_n must be >= 1")
        for name in ("peak_frac", "low_frac"):
            v = getattr(self, name)
            if v is not None and not 0 < v <= 1:
                raise ValueError(f"{name} must be in (0, 1], got {v!r}")

    def describe(self) -> str:
        parts = []
        if self.year is not None:
            parts.append(f"year {self.year}")
        if self.season is not None:
            parts.append(SEASON_LABELS[self.season])
        if self.month is not None:
            parts.append(MONTH_LABELS[self.month - 1])
        return ", ".join(parts) if parts else "all data"
