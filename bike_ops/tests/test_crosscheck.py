import datetime as dt

from bikeops import synthetic
from bikeops.crosscheck import choose_dates, crosscheck, full_summary
from bikeops.loader import load_days, load_hours


def load(tmp_path, **kw):
    hp, dp = synthetic.generate(tmp_path, n_days=200, seed=2, **kw)
    return load_hours(hp).records, load_days(dp).records


def test_clean_data_matches_exactly(tmp_path):
    h, d = load(tmp_path)
    rows = crosscheck(h, d, n=12)
    assert len(rows) == 12 and all(r.status.startswith("OK") for r in rows)
    assert full_summary(h, d)["mismatches"] == 0


def test_corrupted_daily_total_detected(tmp_path):
    h, d = load(tmp_path, corrupt_days=2)
    s = full_summary(h, d)
    assert s["mismatches"] == 2
    rows = crosscheck(h, d, dates=s["mismatch_dates"])
    assert all(r.status == "MISMATCH" and r.diff == -13 for r in rows)


def test_date_missing_from_files(tmp_path):
    h, d = load(tmp_path)
    rows = crosscheck(h, d, dates=[dt.date(2030, 1, 1)])
    assert rows[0].status == "NOT IN HOURLY FILE" and rows[0].diff is None


def test_choose_dates_small_and_spread():
    ds = [dt.date(2011, 1, 1) + dt.timedelta(days=i) for i in range(100)]
    assert choose_dates(ds[:4], 10) == ds[:4]
    pick = choose_dates(ds, 10)
    assert len(pick) == 10 and pick[0] == ds[0] and pick[-1] == ds[-1]
