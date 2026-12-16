# File: app.py
# Author: Jeffrey Salinas
# Description : Process local csv data about SF crime, larceny, rendered into a
#                web page in just python using streamlit
#

# import numpy as np
import streamlit as st
import pandas as pd
import os
import json
from collections import Counter
from datetime import datetime


col1, col2 = st.columns(2)
with col1:
    # Short intro
    st.title("Crime in San Francisco")
    st.write("There is a popular form of crime that San Francisco has become accostomed to, Larceny Theft and more specifically larceny theft from a vehicle. Better known as \"smash and grab.\"")
    st.write("I am curious about what trends and patterns, if any, we can identify by pulling public data from police reports and filtering for larceny theft from a vehicle.")
with col2:
    # image 
    st.image("assets/car-window-break-in.jpg")
    st.caption("POV your macbook is gone")
st.divider()


# 2025 larceny theft records 
st.subheader("Smash and Grabs This Month")

# declare the absolute csv path for curent month
current_month_csv_path = os.path.join(
    os.path.dirname(__file__),
    "current_month_data.csv",
)
last_updated_path = os.path.join(
    os.path.dirname(__file__),
    "data_update_metadata.json",
)
ascii_map_path = os.path.join(
    os.path.dirname(__file__),
    "assets/sf-ascii-map.txt",
)

# area covered by sf-ascii-map.txt
WEST, EAST = -122.52, -122.355
SOUTH, NORTH = 37.705, 37.835
MAP_COLS, MAP_ROWS = 80, 56

# 80 monospace columns at 2cqw fill about 96% of the container
ASCII_MAP_STYLE = """
<style>
.ascii-map { container-type: inline-size; }
.ascii-map pre { color: #1a6e24; font-size: 2cqw; line-height: 0.85; }
.ascii-map b { --tone: #39ff14; color: var(--tone); display: inline-block; transform: scale(1.8); }
.ascii-map .reports-2 { --tone: #ffd600; }
.ascii-map .reports-3 { --tone: #ff3b30; }
.ascii-map span { font-size: 0.8em; margin-right: 1.5em; }
@media (prefers-reduced-motion: no-preference) {
    .ascii-map pre b { animation: appear 12s infinite backwards; }
}
/* repeats because the map starts below the fold */
@keyframes appear {
    0% { opacity: 0; }
    2% { color: #fff; opacity: 1; }
    5% { color: var(--tone); }
    60% { opacity: 1; }
    62%, 100% { opacity: 0; }
}
</style>
"""

ASCII_MAP_KEY = """
<span><b class="reports-1">*</b>: 1 report</span>
<span><b class="reports-2">*</b>: 2 reports</span>
<span><b class="reports-3">*</b>: 3+ reports</span>
"""


def get_file_mtime(path):
    try:
        return os.path.getmtime(path)
    except OSError:
        return None


# Fetch data from csv and cache
@st.cache_data
def load_current_month_data(csv_path, csv_mtime):
    # read saved data from csv
    saved_data = pd.read_csv(csv_path)

    # format incident date time for dt accessor
    saved_data["incident_date"] = pd.to_datetime(saved_data["incident_date"])
    saved_data["incident_datetime"] = pd.to_datetime(saved_data["incident_datetime"])
    saved_data["report_datetime"] = pd.to_datetime(saved_data["report_datetime"])

    return saved_data


# fetch the date the local csv was last updated
@st.cache_data
def load_last_update_date(metadata_path, metadata_mtime):
    if metadata_mtime is None:
        return "Unknown"

    try:
        with open(metadata_path, encoding="utf-8") as metadata_f:
            metadata = json.load(metadata_f)

        last_successful_update = datetime.fromisoformat(
            metadata["last_successful_update"]
        )
    except (FileNotFoundError, KeyError, TypeError, ValueError):
        return "Unknown"

    return (
        f"{last_successful_update:%B} "
        f"{last_successful_update.day}, "
        f"{last_successful_update:%Y}"
    )


def build_ascii_map(incidents):
    with open(ascii_map_path, encoding="utf-8") as map_f:
        grid = [list(line.rstrip("\n").ljust(MAP_COLS)) for line in map_f]

    reports = Counter()
    for incident in incidents.itertuples():
        col = int((incident.longitude - WEST) / (EAST - WEST) * MAP_COLS)
        row = int((NORTH - incident.latitude) / (NORTH - SOUTH) * MAP_ROWS)
        delay = incident.incident_date.day * 0.15
        reports[row, col] += 1
        tone = min(reports[row, col], 3)
        grid[row][col] = f'<b class="reports-{tone}" style="animation-delay: {delay:.2f}s">*</b>'

    map_text = "\n".join("".join(line) for line in grid)
    return f'{ASCII_MAP_STYLE}<div class="ascii-map"><pre>{map_text}</pre>{ASCII_MAP_KEY}</div>'


try:
    # read from local save csv file
    current_month = load_current_month_data(
        current_month_csv_path,
        get_file_mtime(current_month_csv_path),
    )
    last_update_date = load_last_update_date(
        last_updated_path,
        get_file_mtime(last_updated_path),
    )

    if current_month.empty:
        st.write("No incidents this month!")
    else:
        current_month_name = current_month["incident_date"].dt.month_name().iloc[0]

        # categorize incidents by day for chart readability
        # dt.normalize() to remove time, group all incidents on the same day
        current_month_per_day = (
                current_month.assign(
                    incident_day=current_month["incident_date"].dt.normalize()
                )
                .groupby("incident_day")
                .size()
                .reset_index(name="Reports")
                .sort_values("incident_day").set_index("incident_day")
        )

        st.write("Larceny - from vehicle")
        # summarize metrics, verify query to local csv worked successfully

        col3, col4 = st.columns(2)
        with col3:
            st.caption(f"rows loaded from local csv: {len(current_month)}")

        with col4:
            st.caption(f"data last updated on: {last_update_date}")

        # show monthly chart grouped by day
        st.subheader(f"Reported incidents in {current_month_name} grouped by day")
        st.line_chart(current_month_per_day)
        st.divider()

        # if row has coordinates, show on map
        map_data = current_month.dropna(subset=["latitude", "longitude"])

        st.subheader("Incident Map")
        st.html(build_ascii_map(map_data))

        st.write("Here we have the current month's Larceny from a vehicle incidents displayed over a map of San Francisco.") 
        st.write("This is possible because with most police reports latitude and longitude coordinates are included, although they only point to the nearest intersection and not the exact coordinates of the incident.")
except FileNotFoundError:
    st.error("The saved local file was not found")
except Exception as unexpected_error:
    st.error(f"Unexpected error found while running: {unexpected_error}") 
    
