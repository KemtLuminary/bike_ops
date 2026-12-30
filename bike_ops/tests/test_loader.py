import datetime as dt

import pytest

from bikeops.loader import SchemaError, load_hours, split_issues
from bikeops.records import AnalysisConfig
from bikeops import synthetic

HEADER = ("instant,dteday,season,yr,mnth,hr,holiday,weekday,workingday,weathersit,"
          "temp,atemp,hum,windspeed,casual,registered,cnt\n")
GOOD = "1,2011-01-03,1,0,1,8,0,1,1,1,0.24,0.2879,0.81,0.0,3,13,16\n"


def write(tmp_path, *rows, header=HEADER):
    p = tmp_path / "hour.csv"
    p.write_text(header + "".join(rows))
    return p


def test_valid_row_loads(tmp_path):
    res = load_hours(write(tmp_path, GOOD))
    assert len(res.records) == 1 and not res.issues
    assert res.records[0].date == dt.date(2011, 1, 3)


def test_missing_value_reported_separately(tmp_path):
    bad = GOOD.replace(",3,13,16", ",,13,16")
    res = load_hours(write(tmp_path, bad))
    miss, impossible, _ = split_issues(res.issues)
    assert len(res.records) == 0 and len(miss) == 1 and not impossible
    assert miss[0].field == "casual"


def test_impossible_values_excluded(tmp_path):
    rows = [GOOD.replace(",8,0,1,1,1,", ",25,0,1,1,1,"),          # hr 25
            GOOD.replace(",3,13,16", ",-3,13,10"),                 # negative count
            GOOD.replace("0.24,0.2879", "1.5,0.2879"),             # temp > 1
            GOOD.replace(",3,13,16", ",3,13,99"),                  # cnt mismatch
            GOOD.replace("2011-01-03", "2011-02-30")]              # invalid date
    res = load_hours(write(tmp_path, *rows))
    _, impossible, _ = split_issues(res.issues)
    assert len(res.records) == 0
    assert {i.kind for i in impossible} >= {"out_of_range", "inconsistent", "invalid_type"}
    assert res.n_excluded == 5


def test_non_numeric_and_non_integer(tmp_path):
    res = load_hours(write(tmp_path, GOOD.replace(",13,16", ",abc,16"),
                           GOOD.replace(",8,0,1,1,1,", ",8.5,0,1,1,1,")))
    assert len(res.records) == 0 and len(res.issues) == 2


def test_duplicate_hour_rejected(tmp_path):
    res = load_hours(write(tmp_path, GOOD, GOOD.replace("1,2011", "2,2011", 1)))
    assert len(res.records) == 1
    assert any(i.kind == "duplicate" for i in res.issues)


def test_weekday_date_inconsistency(tmp_path):
    res = load_hours(write(tmp_path, GOOD.replace(",0,1,1,1,0.24", ",0,3,1,1,0.24")))
    assert len(res.records) == 0 and res.issues[0].field == "weekday"


def test_zero_humidity_is_warning_only(tmp_path):
    res = load_hours(write(tmp_path, GOOD.replace("0.81", "0.0")))
    assert len(res.records) == 1 and res.issues[0].severity == "warning"


def test_missing_column_and_empty_file(tmp_path):
    with pytest.raises(SchemaError):
        load_hours(write(tmp_path, header="instant,dteday\n"))
    p = tmp_path / "empty.csv"
    p.write_text("")
    with pytest.raises(SchemaError):
        load_hours(p)


def test_missing_file():
    with pytest.raises(FileNotFoundError):
        load_hours("does_not_exist.csv")


def test_config_validation():
    for kw in ({"season": 5}, {"month": 0}, {"peak_n": 0}, {"peak_frac": 1.5}):
        with pytest.raises(ValueError):
            AnalysisConfig(**kw)
