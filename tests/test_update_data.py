# File: tests/test_update_data.py
# Author: Jeffrey Salinas
# Description: Check incident processing without contacting DataSF.
from datetime import datetime

import pandas as pd
import pytest

import update_data as data


@pytest.mark.parametrize(("raw", "expected"), [
    (r"03RD ST \ EGBERT AVE", "3rd St & Egbert Ave"),
    ("11TH ST / FOLSOM ST", "11th St & Folsom St"),
    ("500 Block of JOHNFKENNEDY DR", "500 Block of John F Kennedy Dr"),
    ("800 Block of BRYANT ST", "800 Block of Bryant St"),
])
def test_intersection(raw, expected):
    assert data.format_intersection(raw) == expected


def test_old_incidents():
    rows = pd.DataFrame([
        ["001", "2010-03-02", "08:15", "PETTY THEFT FROM LOCKED AUTO",
         "BAYVIEW", "NONE", "BRYANT ST", "-122.42", "90"],
        ["002", "2011-03-02", "11:30", "ATTEMPTED THEFT FROM UNLOCKED VEHICLE",
         "PARK", "ARREST, CITED", "MARKET ST", "-122.42", "37.77"],
    ], columns=data.OLD_FIELDS.split(","))
    frame = data.prepare_incidents(data.normalize_old(rows))
    assert list(frame.columns) == data.COLUMNS
    assert frame.occurred.iloc[0] == datetime(2010, 3, 2, 8, 15)
    assert frame.reported.isna().all() and frame.neighborhood.isna().all()
    assert frame.locked.tolist() == [True, False]
    assert frame.description.tolist() == [
        "Theft, From Locked Vehicle, Petty", "Theft, From Unlocked Vehicle, Att.",
    ]
    assert frame.district.iloc[0] == "Bayview"
    assert frame.loc[0, ["latitude", "longitude"]].isna().all()
    assert frame.longitude.iloc[1] == -122.42


def test_new_incident_preferences():
    rows = pd.DataFrame([
        ["2020-01-01", report, number, kind, "Theft, From Locked Vehicle, >$950",
         "Open or Active", street, "Park", "Haight Ashbury", lat, "-122.42"]
        for number, kind, lat, report, street in [
            ("1", "Coplogic Supplement", "37.77", "2020-01-01", "A"),
            ("1", "Initial", None, "2020-01-02", "B"),
            ("2", "Initial", "90", "2020-01-01", "C"),
            ("2", "Initial", "37.77", "2020-01-02", "D"),
            ("3", "Initial", "37.77", "2020-01-02", "E"),
            ("3", "Initial", "37.77", "2020-01-01", "F"),
        ]
    ], columns=data.NEW_FIELDS.split(","))
    frame = data.prepare_incidents(data.normalize_new(rows)).set_index("incident_number")
    assert frame.intersection.to_dict() == {"1": "B", "2": "D", "3": "F"}
    assert frame.locked.all()
    assert frame.reported["3"] == datetime(2020, 1, 1)


def test_failed_validation_preserves_snapshot(tmp_path, monkeypatch):
    path = tmp_path / "incidents.parquet"
    path.write_bytes(b"previous")
    monkeypatch.setattr(data, "OUT_FILE", path)
    with pytest.raises(ValueError, match="Missing columns"):
        data.save_incidents(pd.DataFrame(), datetime.now(data.LOCAL_TZ))
    assert path.read_bytes() == b"previous"


def test_validation_tolerates_a_year_without_reports_yet():
    days = pd.date_range("2003-01-01", "2026-12-31", periods=300_001)
    frame = pd.DataFrame({"occurred": days}).reindex(columns=data.COLUMNS)
    data.validate(frame, datetime(2027, 1, 1))
    with pytest.raises(ValueError, match="Missing years"):
        data.validate(frame, datetime(2027, 2, 1))


def test_release_fallback(tmp_path, monkeypatch):
    import data as loader

    def unavailable(url, timeout):
        raise data.requests.Timeout()

    def live(start):
        assert start.date() == (datetime.now(data.LOCAL_TZ) - pd.DateOffset(months=12)).date()
        return pd.DataFrame({"incident_number": ["001"]})

    monkeypatch.setattr(loader, "OUT_FILE", tmp_path / "missing.parquet")
    monkeypatch.setattr(loader.requests, "get", unavailable)
    monkeypatch.setattr(loader, "fetch_incidents", live)
    frame, updated = loader.load_incidents.__wrapped__()
    assert frame.incident_number.tolist() == ["001"]
    assert updated.tzinfo == data.LOCAL_TZ
