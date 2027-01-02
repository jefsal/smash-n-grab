# File: test_reports.py
# Author: Jeffrey Salinas
# Description: Check report filters and citywide comparisons offline.
import pandas as pd

from reports import between, date_range, filter_reports, headlines, ranking


def sample():
    return pd.DataFrame({
        "occurred": pd.to_datetime([
            "2003-01-01 01:00", "2003-01-02 02:00", "2003-01-03 03:00",
            "2024-09-30 23:59", "2024-10-01 00:00", "2025-09-30 23:59",
        ]),
        "district": ["Central"] * 4 + ["Northern", "Out of SF"],
        "locked": [True] * 4 + [False, True],
    })


def test_filters():
    frame = sample()
    first, latest = pd.Timestamp("2003-01-01"), pd.Timestamp("2025-09-30")
    assert date_range(first, latest, "30 days")[0] == pd.Timestamp("2025-09-01")
    assert date_range(first, latest, "5 years")[0] == pd.Timestamp("2020-10-01")
    assert date_range(first, latest, "All") == (first, latest)
    selected = between(frame, *date_range(first, latest, "12 months"))
    assert selected.index.tolist() == [4, 5]
    assert filter_reports(selected, "All districts", "Unlocked").index.tolist() == [4]
    empty = filter_reports(selected, "Northern", "Locked")
    assert empty.empty
    assert ranking(empty, "district").empty
    pd.testing.assert_frame_equal(frame, sample())


def test_headlines():
    figures = headlines(sample(), pd.Timestamp("2003-01-01"), pd.Timestamp("2025-09-30"))
    assert [value for _, value in figures] == ["2", "+100.0%", "-33.3%", "Northern"]
    assert figures[2][0] == "From 2003 peak"


def test_limited_history():
    frame = sample().tail(2)
    first, latest = frame.occurred.dt.normalize()
    assert date_range(first, latest, "5 years") == (first, latest)
    figures = headlines(frame, first, latest)
    assert [value for _, value in figures] == ["2", "N/A", "N/A", "Northern"]
