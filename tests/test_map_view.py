# File: test_map_view.py
# Author: Jeffrey Salinas
# Description: Check map aggregation against small offline incident samples.
import pandas as pd

from map_view import _aggregate


def _sample():
    return pd.DataFrame({
        "latitude": [37.75001, 37.75002, 37.76, None],
        "longitude": [-122.41, -122.41, -122.42, None],
        "intersection": ["A & B", "A & B", "C & D", None],
        "occurred": pd.to_datetime(["2017-12-31", "2018-01-01", "2019-02-01", "2020-01-01"]),
    })


def test_group_nearby_points_and_skip_missing_coordinates():
    frame = _sample()
    points, excluded = _aggregate(frame)
    assert excluded == 0
    assert points.n.tolist() == [2, 1]
    assert points.latest.iloc[0] == pd.Timestamp("2018-01-01")
    pd.testing.assert_frame_equal(frame, _sample())


def test_bryant_placeholder_only_before_2018():
    frame = _sample()
    frame.loc[:1, "intersection"] = "800 Block of Bryant St"
    points, excluded = _aggregate(frame)
    assert excluded == 1
    assert points.n.tolist() == [1, 1]
    assert points.latest.min() == pd.Timestamp("2018-01-01")


def test_empty_and_unmapped():
    for frame in [_sample().iloc[:0], _sample().tail(1)]:
        points, excluded = _aggregate(frame)
        assert points.empty
        assert excluded == 0
