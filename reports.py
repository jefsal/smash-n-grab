# File: reports.py
# Author: Jeffrey Salinas
# Description: Select reports and compare citywide counts.
import pandas as pd

PERIODS = ["12 months", "30 days", "5 years", "All", "Custom"]
DAY = pd.Timedelta(days=1)


def date_range(first, latest, period):
    if period == "All":
        return first, latest
    if period == "30 days":
        start = latest - 29 * DAY
    elif period == "5 years":
        start = latest + DAY - pd.DateOffset(years=5)
    else:
        start = latest + DAY - pd.DateOffset(months=12)
    return max(first, start), latest


def filter_reports(frame, district, vehicle):
    if district != "All districts":
        frame = frame[frame.district == district]
    if vehicle != "All vehicles":
        frame = frame[frame.locked == (vehicle == "Locked")]
    return frame


def between(frame, start, end):
    # the snapshot is sorted by occurrence
    left, right = frame.occurred.searchsorted([start, end + DAY])
    return frame.iloc[left:right]


def ranking(frame, field):
    counts = frame.loc[frame.district != "Out of SF", field].value_counts()
    return counts[counts > 0]


def change(count, baseline):
    if not baseline:
        return "N/A"
    return f"{count / baseline - 1:+.1%}"


def headlines(frame, first, latest):
    start, end = date_range(first, latest, "12 months")
    recent = between(frame, start, end)
    districts = ranking(recent, "district")
    busiest = "N/A"
    if not districts.empty:
        busiest = districts.index[0]

    previous = peak = "N/A"
    label = "From peak year"
    if first.year == 2003:
        earlier = between(frame, start - pd.DateOffset(years=1), start - DAY)
        previous = change(len(recent), len(earlier))
        years = frame.occurred.dt.year.value_counts()
        complete = years[years.index < latest.year]
        if not complete.empty:
            peak = change(len(recent), complete.max())
            label = f"From {complete.idxmax()} peak"

    return [
        ("Reports in 12 months", f"{len(recent):,}"),
        ("From prior 12 months", previous),
        (label, peak),
        ("Busiest district", busiest),
    ]
