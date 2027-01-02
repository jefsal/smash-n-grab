# File: update_data.py
# Author: Jeffrey Salinas
# Description: Rebuild the San Francisco history of thefts from vehicles.
import os
import re
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta
from io import BytesIO
from pathlib import Path
from tempfile import NamedTemporaryFile
from zoneinfo import ZoneInfo

import pandas as pd
import pyarrow as pa
import pyarrow.parquet as pq
import requests
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry

OUT_FILE = Path(__file__).parent / "data" / "incidents.parquet"
LOCAL_TZ = ZoneInfo("America/Los_Angeles")
PAGE_SIZE = 50_000
REPORT_LAG_DAYS = 21  # a new year can have no reports for its first days
OLD_FIELDS = "incidntnum,date,time,descript,pddistrict,resolution,address,x,y"
NEW_FIELDS = (
    "incident_datetime,report_datetime,incident_number,report_type_description,"
    "incident_description,resolution,intersection,police_district,"
    "analysis_neighborhood,latitude,longitude"
)
OLD_FILTER = (
    "date >= '2003-01-01' AND date < '2018-01-01' AND ("
    "descript like '%FROM LOCKED AUTO' OR descript like '%FROM UNLOCKED AUTO' "
    "OR descript IN ('ATTEMPTED THEFT FROM LOCKED VEHICLE',"
    "'ATTEMPTED THEFT FROM UNLOCKED VEHICLE'))"
)
# the old dataset joins some multi-word street names
JOINED_NAMES = {
    "Vanness": "Van Ness", "Northpoint": "North Point", "Johnfkennedy": "John F Kennedy",
    "Pointlobos": "Point Lobos", "Deharo": "De Haro", "Rhodeisland": "Rhode Island",
    "Chinabasin": "China Basin", "Johnmuir": "John Muir", "Twinpeaks": "Twin Peaks",
    "Diamondheights": "Diamond Heights", "Newmontgomery": "New Montgomery",
    "Fairoaks": "Fair Oaks", "Lasalle": "La Salle", "Henryadams": "Henry Adams",
    "Bowlinggreen": "Bowling Green", "Johnfshelley": "John F Shelley",
    "Sancarlos": "San Carlos", "Missionrock": "Mission Rock",
}
COLUMNS = [
    "incident_number", "occurred", "reported", "description", "locked",
    "resolution", "intersection", "district", "neighborhood", "latitude", "longitude",
]


def query(dataset, **params):
    retries = Retry(total=3, backoff_factor=1, status_forcelist=(429, 500, 502, 503, 504))
    with requests.Session() as session:
        session.mount("https://", HTTPAdapter(max_retries=retries))
        response = session.get(
            f"https://data.sf.gov/resource/{dataset}.csv",
            params={f"${key}": value for key, value in params.items()},
            timeout=(10, 90),
        )
        response.raise_for_status()
        return pd.read_csv(BytesIO(response.content), dtype="string")


def fetch_pages(dataset, fields, where):
    count = int(query(dataset, select="count(*)", where=where).iat[0, 0])

    def page(offset):
        return query(
            dataset, select=fields, where=where, order=":id",
            limit=PAGE_SIZE, offset=offset,
        )

    with ThreadPoolExecutor(max_workers=4) as pool:
        rows = pd.concat(pool.map(page, range(0, max(count, 1), PAGE_SIZE)), ignore_index=True)
    if len(rows) != count:
        raise ValueError(f"{dataset}: expected {count} rows, received {len(rows)}")
    return rows


def fetch_recent(start):
    where = (
        "incident_subcategory = 'Larceny - From Vehicle' "
        f"AND incident_datetime >= '{start:%Y-%m-%d}'"
    )
    return fetch_pages("wg3w-h783", NEW_FIELDS, where)


def format_intersection(value):
    value = re.sub(r"\s*[\\/]\s*", " & ", value.title())
    value = re.sub(r"\b0*(\d+)(St|Nd|Rd|Th)\b", lambda m: m[1] + m[2].lower(), value)
    value = re.sub(r"[A-Za-z]+", lambda m: JOINED_NAMES.get(m[0], m[0]), value)
    return value.replace(" Block Of ", " Block of ")


def normalize_old(rows):
    locked = rows.descript.str.contains("FROM LOCKED")
    vehicle = locked.map({True: "Locked", False: "Unlocked"})
    kind = rows.descript.str.split().str[0].map({
        "PETTY": "Petty", "GRAND": "Grand", "ATTEMPTED": "Att.",
    })
    return pd.DataFrame({
        "incident_number": rows.incidntnum,
        "occurred": pd.to_datetime(rows.date.str[:10] + " " + rows.time),
        "reported": pd.NaT,
        "description": "Theft, From " + vehicle + " Vehicle, " + kind,
        "locked": locked,
        "resolution": rows.resolution.str.title().replace("None", "No resolution"),
        "intersection": rows.address,
        "district": rows.pddistrict.str.title(),
        "neighborhood": pd.NA,
        "latitude": rows.y,
        "longitude": rows.x,
        "supplement": False,
    })


def normalize_new(rows):
    return pd.DataFrame({
        "incident_number": rows.incident_number,
        "occurred": pd.to_datetime(rows.incident_datetime),
        "reported": pd.to_datetime(rows.report_datetime),
        "description": rows.incident_description,
        "locked": rows.incident_description.str.contains("From Locked"),
        "resolution": rows.resolution,
        "intersection": rows.intersection,
        "district": rows.police_district,
        "neighborhood": rows.analysis_neighborhood,
        "latitude": rows.latitude,
        "longitude": rows.longitude,
        "supplement": rows.report_type_description.str.contains("Supplement", na=False),
    })


def clean_coordinates(frame):
    lat = pd.to_numeric(frame.latitude, errors="coerce").astype(float)
    lon = pd.to_numeric(frame.longitude, errors="coerce").astype(float)
    # use the map bounds to reject placeholder coordinates
    valid = lat.between(37.705, 37.835) & lon.between(-122.52, -122.355)
    frame["latitude"] = lat.where(valid)
    frame["longitude"] = lon.where(valid)


def prepare_incidents(rows):
    frame = rows.copy()
    clean_coordinates(frame)
    frame["missing_location"] = frame.latitude.isna()
    frame = (
        frame.sort_values(["supplement", "missing_location", "reported"])
        .drop_duplicates("incident_number")[COLUMNS]
        .sort_values("occurred", ignore_index=True)
    )
    frame["locked"] = frame.locked.astype("boolean")
    frame["incident_number"] = frame.incident_number.astype("string")
    frame["intersection"] = frame.intersection.astype("category").map(
        format_intersection, na_action="ignore"
    )
    for column in ["description", "resolution", "intersection", "district", "neighborhood"]:
        frame[column] = frame[column].astype("category")
    return frame


def fetch_incidents(start=datetime(2003, 1, 1)):
    frames = []
    if start.year < 2018:
        old = normalize_old(fetch_pages("tmnf-yvry", OLD_FIELDS, OLD_FILTER))
        frames.append(old[old.occurred >= start])
        start = datetime(2018, 1, 1)
    frames.append(normalize_new(fetch_recent(start)))
    return prepare_incidents(pd.concat(frames, ignore_index=True))


def validate(frame, now):
    missing = set(COLUMNS) - set(frame.columns)
    if missing:
        raise ValueError(f"Missing columns: {sorted(missing)}")
    if len(frame) <= 300_000:
        raise ValueError(f"Too few incidents: {len(frame)}")
    oldest_allowed = now.date() - timedelta(days=REPORT_LAG_DAYS)
    years = set(range(2003, oldest_allowed.year + 1)) - set(frame.occurred.dt.year)
    if years:
        raise ValueError(f"Missing years: {sorted(years)}")
    latest = frame.occurred.max().date()
    if not oldest_allowed <= latest <= now.date():
        raise ValueError(f"Unexpected latest incident date: {latest}")


def save_incidents(frame, now):
    validate(frame, now)
    table = pa.Table.from_pandas(frame, preserve_index=False)
    metadata = dict(table.schema.metadata)
    metadata[b"updated_at"] = now.isoformat(timespec="seconds").encode()
    OUT_FILE.parent.mkdir(exist_ok=True)
    with NamedTemporaryFile(dir=OUT_FILE.parent, delete=False) as temp:
        path = Path(temp.name)
    try:
        pq.write_table(table.replace_schema_metadata(metadata), path, compression="zstd")
        os.replace(path, OUT_FILE)
    finally:
        path.unlink(missing_ok=True)


if __name__ == "__main__":
    incidents = fetch_incidents()
    save_incidents(incidents, datetime.now(LOCAL_TZ))
    print(f"Saved {len(incidents):,} incidents to {OUT_FILE}")
