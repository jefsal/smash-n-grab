# File: data.py
# Author: Jeffrey Salinas
# Description: Load vehicle theft incidents for Streamlit.
import logging
from datetime import datetime
from io import BytesIO

import pandas as pd
import pyarrow.parquet as pq
import requests
import streamlit as st

from update_data import LOCAL_TZ, OUT_FILE, fetch_incidents

RELEASE_URL = "https://github.com/jefsal/smash-n-grab/releases/download/data/incidents.parquet"
logger = logging.getLogger(__name__)


def read_snapshot(source):
    table = pq.read_table(source)
    updated = datetime.fromisoformat(table.schema.metadata[b"updated_at"].decode())
    return table.to_pandas(), updated.astimezone(LOCAL_TZ)


# treat the returned frame as read-only
@st.cache_data(ttl=3600, show_spinner="Loading San Francisco incidents…")
def load_incidents() -> tuple[pd.DataFrame, datetime]:
    if OUT_FILE.exists():
        return read_snapshot(OUT_FILE)

    logger.info("No local snapshot, downloading the GitHub release")
    try:
        response = requests.get(RELEASE_URL, timeout=(5, 30))
        response.raise_for_status()
        return read_snapshot(BytesIO(response.content))
    except (OSError, ValueError, KeyError, TypeError) as error:
        logger.warning("Release unavailable (%s), fetching 12 months from DataSF", error)

    start = datetime.now(LOCAL_TZ).replace(tzinfo=None) - pd.DateOffset(months=12)
    return fetch_incidents(start), datetime.now(LOCAL_TZ)
