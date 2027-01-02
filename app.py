# File: app.py
# Author: Jeffrey Salinas
# Description: Display vehicle theft incidents in San Francisco.
import os
from collections import Counter

import streamlit as st

from data import load_incidents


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


def build_ascii_map(incidents):
    with open(ascii_map_path, encoding="utf-8") as map_f:
        grid = [list(line.rstrip("\n").ljust(MAP_COLS)) for line in map_f]

    reports = Counter()
    for incident in incidents.itertuples():
        col = int((incident.longitude - WEST) / (EAST - WEST) * MAP_COLS)
        row = int((NORTH - incident.latitude) / (NORTH - SOUTH) * MAP_ROWS)
        if not (0 <= row < MAP_ROWS and 0 <= col < MAP_COLS):
            continue
        delay = incident.occurred.day * 0.15
        reports[row, col] += 1
        tone = min(reports[row, col], 3)
        grid[row][col] = f'<b class="reports-{tone}" style="animation-delay: {delay:.2f}s">*</b>'

    map_text = "\n".join("".join(line) for line in grid)
    return f'{ASCII_MAP_STYLE}<div class="ascii-map"><pre>{map_text}</pre>{ASCII_MAP_KEY}</div>'


try:
    incidents, updated = load_incidents()
    if incidents.empty:
        st.write("No incidents available.")
    else:
        latest = incidents.occurred.max()
        current_month = incidents[incidents.occurred >= latest.to_period("M").start_time]
        last_update_date = updated.strftime("%B %d, %Y")
        current_month_name = latest.strftime("%B %Y")
        st.subheader(f"Smash and Grabs in {current_month_name}")

        # categorize incidents by day for chart readability
        # dt.normalize() to remove time, group all incidents on the same day
        current_month_per_day = (
                current_month.assign(
                    incident_day=current_month["occurred"].dt.normalize()
                )
                .groupby("incident_day")
                .size()
                .reset_index(name="Reports")
                .sort_values("incident_day").set_index("incident_day")
        )

        st.write("Larceny - from vehicle")

        col3, col4 = st.columns(2)
        with col3:
            st.caption(f"incidents: {len(current_month)}")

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

        st.write("The map shows incidents with known locations.")
        st.write("This is possible because with most police reports latitude and longitude coordinates are included, although they only point to the nearest intersection and not the exact coordinates of the incident.")
except FileNotFoundError:
    st.error("The saved local file was not found")
except Exception as unexpected_error:
    st.error(f"Unexpected error found while running: {unexpected_error}") 
    
