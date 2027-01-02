# File: map_view.py
# Author: Jeffrey Salinas
# Description: Explore San Francisco vehicle theft incidents by intersection.
import json
from html import escape

import numpy as np
import pandas as pd
import pydeck as pdk
import streamlit as st
from pydeck.bindings.json_tools import default_serialize

BRYANT = "800 Block of Bryant St"
COORDS = ["longitude", "latitude"]
LAYER = "intersections"
# CARTO dark matter, recolored so water matches the page background
MAP_STYLE = "app/static/map-style.json"
TOOLTIP = {
    "html": "<b>{name}</b><br/>{total}<br/>Latest incident · {latest}",
    "style": {
        "backgroundColor": "#0a0a0a",
        "color": "#ededed",
        "fontFamily": "inherit",
        "fontSize": "14px",
        "padding": "10px 14px",
        "border": "1px solid rgba(255,255,255,0.1)",
    },
}

_viewport = st.components.v2.component(
    "map_viewport",
    js="""
    export default function({setStateValue, data}) {
        const small = window.matchMedia("(max-width: 640px)")
        const update = () => setStateValue("mobile", small.matches)
        update()
        small.addEventListener("change", update)
        const scrollPage = event => {
            if (event.ctrlKey || event.metaKey) return
            if (event.target.closest(".st-key-" + CSS.escape(data))) {
                event.stopPropagation()
            }
        }
        window.addEventListener("wheel", scrollPage, {capture: true, passive: true})
        return () => {
            small.removeEventListener("change", update)
            window.removeEventListener("wheel", scrollPage, true)
        }
    }
    """,
)

STYLE = """
<style>
[data-testid="stDeckGlJsonChart"] {
    background: #0a0a0a;
    border: none;
    border-radius: 0;
}
[data-testid="stDeckGlJsonChart"] canvas {
    mask-image: linear-gradient(to right, transparent, black 6%, black 94%, transparent),
                linear-gradient(transparent, black 7%, black 93%, transparent);
    mask-composite: intersect;
}
@media (max-width: 640px) {
    [data-testid="stDeckGlJsonChart"] .deck-tooltip {
        transform: none !important;
        top: 0 !important;
        left: 0 !important;
        max-width: 75%;
        white-space: normal !important;
    }
}
.incident-row {
    display: flex;
    justify-content: space-between;
    gap: 1rem;
    padding: .8rem 0;
    font-size: .92rem;
    color: #ededed;
    border-bottom: 1px solid rgba(255,255,255,.1);
    font-variant-numeric: tabular-nums;
}
.incident-row strong {color: #39ff14}
.incident-row small {color: #a1a1a1; font-size: .84rem}
</style>
"""


class _MapDeck(pdk.Deck):
    def to_json(self):
        # omit pretty printing for tens of thousands of points
        return json.dumps(self, default=default_serialize, separators=(",", ":"))


def _placeholder(frame):
    return frame.intersection.eq(BRYANT).fillna(False) & frame.occurred.lt("2018-01-01")


def _aggregate(frame):
    placeholder = _placeholder(frame)
    valid = frame.latitude.notna() & frame.longitude.notna() & ~placeholder
    rows = frame.loc[valid, [*COORDS, "intersection", "occurred"]]
    rows[COORDS] = rows[COORDS].round(4)
    points = (
        rows.groupby(COORDS, sort=False)
        .agg(name=("intersection", "last"), n=("occurred", "size"), latest=("occurred", "max"))
        .reset_index()
        .sort_values("n", ascending=False, kind="stable", ignore_index=True)
    )
    points["name"] = points.name.astype("str").fillna("Unnamed intersection")
    return points, int(placeholder.sum())


@st.cache_data(max_entries=8, show_spinner=False)
def _cached_points(fingerprint, _frame):
    return _aggregate(_frame)


def _points(frame):
    # hash only the four columns used for grouping, including every filtered row
    values = frame[[*COORDS, "intersection", "occurred"]]
    fingerprint = pd.util.hash_pandas_object(values, index=False).values.tobytes()
    return _cached_points(fingerprint, frame)


def _layer(points):
    data = points[COORDS].copy()
    data["name"] = points.name.map(escape)
    data["total"] = points.n.astype(str) + " incidents"
    data.loc[points.n == 1, "total"] = "1 incident"
    data["latest"] = points.latest.dt.strftime("%b %-d, %Y")
    # cap the largest initial circle at about 15 px across date ranges
    scale = min(55, 400 / np.sqrt(points.n.max()))
    data["radius"] = (np.sqrt(points.n) * scale).round(1)
    strength = np.log1p(points.n) / np.log1p(points.n.max())
    data["alpha"] = (54 + 190 * strength).astype(int)
    minimum = 2.5
    if len(points) > 10000:
        minimum = 1.25
    return pdk.Layer(
        "ScatterplotLayer", data.to_dict("records"), id=LAYER, pickable=True,
        get_position="[longitude, latitude]", get_radius="radius",
        radius_min_pixels=minimum, radius_max_pixels=26,
        get_fill_color="[57, 255, 20, alpha]", stroked=True,
        get_line_color=[10, 10, 10, 160], line_width_units="pixels", get_line_width=0.65,
        auto_highlight=True, highlight_color=[237, 237, 237, 180],
    )


def _ranking(points):
    st.markdown("#### Top intersections")
    st.caption("Select a circle to see individual incidents.")
    rows = [
        f'<div class="incident-row"><span>{escape(p.name)}</span><strong>{p.n:,}</strong></div>'
        for p in points.head(10).itertuples()
    ]
    st.html("".join(rows))


def _description(value):
    text = value.replace("Theft, From ", "Theft from ").replace(" Vehicle", " vehicle")
    text = text.replace("Locked", "locked").replace("Unlocked", "unlocked")
    if text.endswith(", Att."):
        return "Attempted " + text.removesuffix(", Att.").lower()
    return text


def _details(rows, name):
    st.markdown(f"#### {name}")
    total = f"{len(rows):,} incidents"
    if len(rows) == 1:
        total = "1 incident"
    st.write(f"{total} · {rows.locked.mean():.0%} from locked cars")
    st.caption("Select the circle again to clear.")
    items = []
    for row in rows.sort_values("occurred", ascending=False).itertuples():
        description = _description(row.description)
        items.append(
            f'<div class="incident-row"><div>{row.occurred:%b %-d, %Y · %-I:%M %p}<br>'
            f"<small>{escape(description)}<br>Police status · {escape(row.resolution)}</small>"
            "</div></div>"
        )
    height = "content"
    if len(rows) > 4:
        height = 450
    with st.container(height=height, border=False):
        st.html("".join(items))


def _sidebar(frame, points, event):
    selected = event.selection.objects.get(LAYER, [])
    if selected:
        point = selected[0]
        match = (
            frame.longitude.round(4).eq(point["longitude"])
            & frame.latitude.round(4).eq(point["latitude"])
            & ~_placeholder(frame)
        )
        if match.any():
            rows = frame.loc[match]
            names = rows.intersection.dropna()
            name = "Unnamed intersection"
            if len(names):
                name = names.iloc[-1]
            _details(rows, name)
            return
    _ranking(points)


def render_map(incidents: pd.DataFrame, key: str = "map") -> None:
    if incidents.empty:
        st.caption("No incidents match these filters.")
        return
    points, excluded = _points(incidents)
    missing = len(incidents) - points.n.sum()
    caption = "Locations show the nearest intersection or block, not exact addresses."
    if missing == 1:
        caption += " 1 incident is off the map."
    else:
        caption += f" {missing:,} incidents are off the map."
    if excluded:
        caption += f" This includes {excluded:,} before 2018 at {BRYANT}, a likely placeholder."
    if points.empty:
        st.caption("No locations to show. " + caption)
        return

    st.html(STYLE)
    viewport = _viewport(data=key, key=f"{key}_viewport", on_mobile_change=lambda: None)
    if viewport.mobile is None:
        return
    height, zoom = 620, 11.15
    if viewport.mobile:
        height, zoom = 410, 10.45
    else:
        caption += " Hold Ctrl or ⌘ and scroll to zoom."
    chart, details = st.columns([2.4, 1], gap="medium")
    with chart:
        deck = _MapDeck(
            layers=[_layer(points)], map_style=MAP_STYLE, tooltip=TOOLTIP,
            initial_view_state=pdk.ViewState(latitude=37.765, longitude=-122.439, zoom=zoom),
            views=[pdk.View(type="MapView", controller={"scrollZoom": {"speed": 0.005}})],
        )
        event = st.pydeck_chart(
            deck, key=key, height=height, on_select="rerun", selection_mode="single-object"
        )
        st.caption(caption)
    with details:
        _sidebar(incidents, points, event)
