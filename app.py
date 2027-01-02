# File: app.py
# Author: Jeffrey Salinas
# Description: Display vehicle theft incidents in San Francisco.
import pandas as pd

import streamlit as st

from data import load_incidents
from map_view import render_map

st.set_page_config(layout="wide")


col1, col2 = st.columns(2)
with col1:
    # Short intro
    st.title("Crime in San Francisco")
    st.write("There is a popular form of crime that San Francisco has become accostomed to, Larceny Theft and more specifically larceny theft from a vehicle. Better known as \"smash and grab.\"")
    st.write("I am curious about what trends and patterns, if any, we can identify by pulling public data from police reports and filtering for larceny theft from a vehicle.")
with col2:
    # image 
    st.image("assets/car-window-break-in.jpg")

st.divider()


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

        st.subheader("Incidents in the last 12 months")
        start = latest - pd.DateOffset(months=12)
        render_map(incidents[incidents.occurred > start])
except FileNotFoundError:
    st.error("The saved local file was not found")
except Exception as unexpected_error:
    st.error(f"Unexpected error found while running: {unexpected_error}")
