import numpy as np
import pytest

from bikeops import synthetic
from bikeops.analysis import (EmptySelectionError, analyze, contiguous_blocks,
                              group_stats, hourly_profile, low_hours, peak_hours)
from bikeops.loader import load_hours
from bikeops.records import AnalysisConfig


@pytest.fixture(scope="module")
def hours(tmp_path_factory):
    d = tmp_path_factory.mktemp("data")
    hp, _ = synthetic.generate(d, n_days=120, seed=1)
    return load_hours(hp).records


def test_group_stats_matches_manual():
    st = group_stats(np.array([1, 1, 2]), np.array([10, 20, 5]))
    assert st[1].mean == 15 and st[1].n == 2 and st[2].total == 5


def test_hourly_profile_nan_for_missing_hours():
    p = hourly_profile(np.array([0, 0, 5]), np.array([2.0, 4.0, 9.0]))
    assert p[0] == 3 and p[5] == 9 and np.isnan(p[1])


def test_peak_and_low_hours_top_n_and_frac():
    p = np.array([1.0, 5, 9, 10, 2] + [np.nan] * 19)
    assert peak_hours(p, n=2) == [3, 2]
    assert peak_hours(p, frac=0.5) == [3, 2, 1]
    assert low_hours(p, n=1) == [0]
    assert low_hours(p, frac=0.2) == [0, 4]


def test_peak_hours_all_nan_is_empty():
    assert peak_hours(np.full(24, np.nan)) == []


def test_contiguous_blocks():
    assert contiguous_blocks([5, 0, 1, 2, 6]) == [(0, 2), (5, 6)]
    assert contiguous_blocks([]) == []


def test_analysis_totals_consistent(hours):
    res = analyze(hours)
    assert res.total_rentals == sum(r.cnt for r in hours)
    assert res.riders["casual"]["total"] + res.riders["registered"]["total"] == res.total_rentals
    assert res.weekday_hour.shape == (7, 24)


def test_season_and_month_selection(hours):
    res = analyze(hours, AnalysisConfig(season=2))
    assert set(res.by_season) == {2}
    res = analyze(hours, AnalysisConfig(month=1))
    assert set(res.by_month) == {1}


def test_empty_selection_raises(hours):
    with pytest.raises(EmptySelectionError):
        analyze(hours, AnalysisConfig(month=12))       # 120 days only reach April
    with pytest.raises(EmptySelectionError):
        analyze([], AnalysisConfig())
