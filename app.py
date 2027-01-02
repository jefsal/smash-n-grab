# File: app.py
# Author: Jeffrey Salinas
# Description: Explore reports of theft from vehicles in San Francisco.
from datetime import date
from html import escape

import pandas as pd
import streamlit as st

import charts
from data import load_incidents
from map_view import render_map
from reports import PERIODS, between, date_range, filter_reports, headlines

STYLE = """
<style>
.stMainBlockContainer {max-width: 1240px; padding-top: 4rem}
[data-testid="stCaptionContainer"] {opacity:1}
@media(max-width:760px) {.stMainBlockContainer h1 {font-size:34px !important}}
[data-testid="stCaptionContainer"], .stats {color: #a1a1a1}
.stats {display:grid; grid-template-columns:repeat(4,1fr); gap:1rem; font-size:14px;
    padding:1.4rem 0; margin:.4rem 0; border-block:1px solid #ffffff1a}
.stats strong {display:block; font:500 clamp(21px,2.4vw,32px) 'Geist Mono';
    color:#ededed; letter-spacing:-.05em; margin-top:4px}
.stats div:last-child strong {font-family:Geist}
#vg-tooltip-element.vg-tooltip {font:13px Geist; background:#171717; color:#ededed;
    border:1px solid #ffffff1a; box-shadow:none}
#vg-tooltip-element.vg-tooltip td.value {font-family:'Geist Mono'}
#vg-tooltip-element.vg-tooltip td.key {color:#a1a1a1}
@media(max-width:760px) {.stats {grid-template-columns:repeat(2,1fr); font-size:13px}}
</style>
"""


def custom_dates(first, latest, start, end):
    if "dates" not in st.session_state:
        try:
            left, right = map(date.fromisoformat, st.query_params.get_all("dates"))
            if first.date() <= left <= right <= latest.date():
                start, end = pd.Timestamp(left), pd.Timestamp(right)
        except ValueError:
            pass
        st.session_state.dates = (start.date(), end.date())
    dates = st.date_input(
        "Incident dates", min_value=first.date(), max_value=latest.date(), key="dates",
    )
    if len(dates) != 2:
        st.caption("Choose a start and end date.")
        st.stop()
    values = [d.isoformat() for d in dates]
    if st.query_params.get_all("dates") != values:
        st.query_params.dates = values
    return tuple(map(pd.Timestamp, dates))


def filters(frame, first, latest):
    columns = st.columns(3)
    binding = "query-params"
    # chart callbacks also change the range, outside the widget's url binding
    initial = st.query_params.get("period", PERIODS[0])
    if initial in PERIODS:
        st.session_state.setdefault("period", initial)
    period = columns[0].selectbox("Time range", PERIODS, key="period")
    if period != initial:
        st.query_params.period = period
    districts = ["All districts", *sorted(frame.district.dropna().unique())]
    district = columns[1].selectbox("Police district", districts, key="district", bind=binding)
    vehicle = columns[2].selectbox(
        "Vehicle", ["All vehicles", "Locked", "Unlocked"], key="vehicle", bind=binding,
    )
    start, end = date_range(first, latest, period)
    if period == "Custom":
        start, end = custom_dates(first, latest, start, end)
    elif "dates" in st.query_params:
        del st.query_params["dates"]
    return filter_reports(frame, district, vehicle), start, end


def about():
    st.subheader("About the data")
    st.write(
        "I count each police incident number once, by the date it happened. "
        "These reports include attempted thefts and miss break-ins nobody reported. "
        "The data refreshes daily. Late reports can change the latest weeks."
    )
    st.write(
        "DataSF publishes [historical reports](https://data.sf.gov/d/tmnf-yvry) "
        "and [reports since 2018](https://data.sf.gov/d/wg3w-h783). "
        "The earlier records use vehicle theft descriptions. The newer ones use "
        "the Larceny - From Vehicle category and include neighborhoods and report dates. "
        "Counts differ by about 6% in months covered by both sources."
    )


def main():
    st.set_page_config(page_title="Smash and grab · San Francisco", layout="wide")
    st.html(STYLE)
    st.title("Smash and grab")
    st.write("I wanted to see when and where people report car break-ins in San Francisco.")
    frame, updated = load_incidents()
    if frame.empty:
        st.write("No reports available.")
        return
    first = frame.occurred.min().normalize()
    latest = frame.occurred.max().normalize()
    st.caption(f"Updated {updated:%b %d, %Y at %I:%M %p %Z} · Latest incident {latest:%b %d, %Y}")
    if first.year != 2003:
        st.caption("Only the last 12 months are available. Historical comparisons are unavailable.")
    figures = "".join(
        f"<div>{label}<strong>{escape(value)}</strong></div>"
        for label, value in headlines(frame, first, latest)
    )
    st.html(f'<div class="stats">{figures}</div>')
    history, start, end = filters(frame, first, latest)
    selected = between(history, start, end)
    st.caption(f"{len(selected):,} reports · {start:%b %d, %Y} to {end:%b %d, %Y}")
    if selected.empty:
        st.write("No reports match these filters. Try a wider date range or another district.")
    else:
        render_map(selected)
    if not history.empty:
        charts.history(history, first, latest, start, end)
    if not selected.empty:
        charts.details(selected, start, end, first, latest)
    st.divider()
    about()


main()
