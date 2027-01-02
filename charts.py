# File: charts.py
# Author: Jeffrey Salinas
# Description: Chart aggregated San Francisco police reports.
import altair as alt
import pandas as pd
import streamlit as st

from reports import DAY, ranking

GREEN = "#39ff14"
GRAY = "#a1a1a1"
MONO = "Geist Mono"
SEAM = pd.Timestamp("2018-01-01")
TOP_PLACES = 12


def styled(chart, height):
    return (
        chart.properties(height=height, background="transparent")
        .configure_view(stroke=None)
        .configure_axis(
            labelFont=MONO, labelColor=GRAY, labelPadding=8, domain=False,
            ticks=False, gridColor="rgba(255,255,255,0.1)", title=None,
        )
    )


def show(chart, height):
    st.altair_chart(styled(chart, height), width="stretch", theme=None)


def totals(frame, start, end, latest, frequency):
    periods = pd.period_range(start, end, freq=frequency)
    counts = frame.occurred.dt.to_period(frequency).value_counts()
    result = pd.DataFrame({
        "reports": counts.reindex(periods, fill_value=0).to_numpy(),
        "date": periods.start_time,
        "until": (periods + 1).start_time,
    })
    result["date"] = result.date.clip(lower=start)
    result["until"] = result.until.clip(upper=end + DAY)
    result["partial"] = result.until > latest.to_period("M").start_time
    return result


def time_base(data):
    return alt.Chart(data).encode(
        x=alt.X("date:T", axis=alt.Axis(grid=False, tickCount=5, labelOverlap=True)),
        y=alt.Y("reports:Q", axis=alt.Axis(tickCount=5, format=",d", tickMinStep=1)),
    )


def bars(base, color, tooltips, gap=0):
    hover = alt.selection_point(on="pointerover", fields=["date"], empty=False, clear="pointerout")
    return base.mark_rect(xOffset=gap, x2Offset=-gap).encode(
        x2="until:T", y2=alt.datum(0),
        color=alt.condition(hover, alt.value("#ededed"), alt.value(color)),
        opacity=alt.condition("datum.partial", alt.value(.46), alt.value(.85)),
        tooltip=tooltips,
    ).add_params(hover)


def apply_brush(first, latest):
    bounds = st.session_state.history.selection.get("span_dates", {}).get("date")
    if bounds:
        dates = pd.to_datetime(bounds, unit="ms", utc=True).tz_localize(None)
        dates = dates.to_series().clip(first, latest)
        st.session_state.period = "Custom"
        st.session_state.dates = tuple(dates.dt.date)


def history(frame, first, latest, start, end):
    st.subheader("Monthly reports")
    note = f"{latest:%B %Y} is incomplete."
    if first.year == 2003:
        note += " The white line shows the 12-month average. The dashed line marks the source change in 2018."
    st.caption(note + " Drag across the chart to select dates.")
    data = totals(frame, first, latest, latest, "M")
    data["period"] = data.date.dt.strftime("%b %Y")
    data.loc[data.partial, "period"] += " (incomplete)"
    data["average"] = data.reports.rolling(12).mean()
    data.loc[data.partial, "average"] = float("nan")
    base = time_base(data)
    tips = [
        alt.Tooltip("period:N", title="Month"),
        alt.Tooltip("reports:Q", title="Reports", format=","),
    ]
    if first.year == 2003:
        tips.append(alt.Tooltip("average:Q", title="12-month average", format=",.0f"))
    layers = [
        alt.Chart(pd.DataFrame({"date": [start], "end": [end + DAY]}))
        .mark_rect(color=GREEN, opacity=.12).encode(x="date:T", x2="end:T"),
        bars(base, "#43863d", tips),
        base.transform_filter("!datum.partial").mark_line(color="#ededed", strokeWidth=1.7)
        .encode(y="average:Q"),
    ]
    if first.year == 2003:
        layers.append(alt.Chart(pd.DataFrame({"date": [SEAM]})).mark_rule(
            color=GRAY, strokeDash=[4, 4],
        ).encode(x="date:T"))
        peak = data[~data.partial].nlargest(1, "reports")
        if not peak.empty and peak.reports.iloc[0]:
            peak["label"] = peak.date.dt.strftime("%b %Y") + f" · {peak.reports.iloc[0]:,}"
            layers.append(time_base(peak).mark_text(
                dy=-12, font=MONO, color="#ededed",
            ).encode(text="label:N"))
    brush = alt.selection_interval(name="span_dates", encodings=["x"], mark=alt.BrushConfig(fill=GREEN))
    chart = alt.layer(*layers).add_params(brush)
    st.altair_chart(styled(chart, 270), width="stretch", theme=None, key="history",
                    on_select=lambda: apply_brush(first, latest), selection_mode="span_dates")


def timeline(frame, start, end, latest):
    days = (end - start).days
    if days < 90:
        frequency, unit = "D", "day"
    elif days < 730:
        frequency, unit = "W-SUN", "week"
    else:
        frequency, unit = "M", "month"
    st.subheader(f"Reports by {unit}")
    data = totals(frame, start, end, latest, frequency)
    data["period"] = data.date.dt.strftime("%b %d, %Y")
    if data.partial.any():
        data.loc[data.partial, "period"] += " (incomplete)"
        st.caption(f"Dimmed bars include {latest:%B %Y}. Reports are still coming in.")
    tips = [alt.Tooltip("period:N", title="Starting"), alt.Tooltip("reports:Q", title="Reports", format=",")]
    show(bars(time_base(data), GREEN, tips, gap=min(.45, 25 / len(data))), 210)


def heatmap(frame):
    st.subheader("Day and hour")
    st.caption("Midnight often stands in for an unknown time, so its count is inflated.")
    stamp = frame.occurred.dt
    grid = pd.MultiIndex.from_product([range(7), range(24)], names=["day", "hour"])
    data = frame.groupby([stamp.weekday, stamp.hour]).size().reindex(grid, fill_value=0)
    data = data.rename("reports").reset_index()
    days = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"]
    data["weekday"] = data.day.map(dict(enumerate(days)))
    data["time"] = data.hour.map("{:02}:00".format)
    hover = alt.selection_point(on="pointerover", clear="pointerout", empty=False)
    chart = alt.Chart(data).mark_rect(strokeWidth=1).encode(
        x=alt.X("hour:O", axis=alt.Axis(labelAngle=0, values=list(range(0, 24, 3)))),
        y=alt.Y("weekday:N", sort=days),
        color=alt.Color("reports:Q", scale=alt.Scale(range=["#142214", GREEN]), legend=None),
        stroke=alt.condition(hover, alt.value("#ededed"), alt.value("#0a0a0a")),
        tooltip=[
            alt.Tooltip("weekday:N", title="Day"),
            alt.Tooltip("time:N", title="Hour"),
            alt.Tooltip("reports:Q", title="Reports", format=","),
        ],
    ).add_params(hover)
    show(chart, 210)


def places(frame, start):
    field = "district"
    if start >= SEAM:
        field = "neighborhood"
    st.subheader(f"Reports by {field}")
    ranked = ranking(frame, field)
    if len(ranked) > TOP_PLACES:
        st.caption(f"The {TOP_PLACES} with the most reports, out of {len(ranked)}.")
    data = ranked.head(TOP_PLACES).rename("reports").reset_index()
    if data.empty:
        st.caption("No locations to rank in San Francisco.")
        return
    hover = alt.selection_point(on="pointerover", clear="pointerout", empty=False)
    chart = alt.Chart(data).mark_bar(height=12).encode(
        y=alt.Y(f"{field}:N", sort="-x", axis=alt.Axis(labelLimit=210)),
        x=alt.X("reports:Q", axis=alt.Axis(tickCount=4, format="~s", tickMinStep=1)),
        color=alt.condition(hover, alt.value("#ededed"), alt.value(GREEN)),
        tooltip=[
            alt.Tooltip(field + ":N", title=field.title()),
            alt.Tooltip("reports:Q", title="Reports", format=","),
        ],
    ).add_params(hover)
    show(chart, len(data) * 25)


def details(frame, start, end, first, latest):
    # the full range by month would repeat the history chart
    if (start, end) != (first, latest) or (end - start).days < 730:
        timeline(frame, start, end, latest)
    heatmap(frame)
    places(frame, start)
