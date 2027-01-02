# /// script
# dependencies = ["pandas>=2.2", "pyarrow", "scipy"]
# ///
import gzip
import json
from pathlib import Path

import numpy as np
import pandas as pd
from scipy.spatial import cKDTree

ROOT = Path(__file__).resolve().parent
OUT = ROOT / "site/public/data"


def neighborhoods(rows, places):
    names = rows.neighborhood.astype("string")
    known = names.notna() & rows.place.ne(0) & rows.occurred.ge("2018")
    observed = names[known].groupby(rows.place).agg(lambda s: s.mode().iat[0])
    # local metres, with longitude scaled at San Francisco's latitude
    xy = places[["longitude", "latitude"]].to_numpy() * [88100, 111000]
    tree = cKDTree(xy[observed.index - 1])
    distances, indices = tree.query(xy, k=4)
    nearest = pd.Series(observed.to_numpy()[indices[:, 0]], index=places.index)
    votes = observed.to_numpy()[indices]
    consensus = (votes[:, :3] == votes[:, :1]).all(axis=1)
    nearest = nearest.where((distances[:, 0] <= 100) & (consensus | (distances[:, 0] == 0)))

    # validate without using any reports at the test location
    other = pd.Series(observed.to_numpy()[indices[:, 1]], index=places.index)
    agree = (votes[:, 1:] == votes[:, 1:2]).all(axis=1)
    prediction = rows.place[known].map(other.where((distances[:, 1] <= 100) & agree))
    score = prediction.dropna().eq(names.loc[prediction.dropna().index])
    print(f"Within 100 m, held-out agreement {score.mean():.2%} on {len(score):,}/{known.sum():,}")
    old = rows.occurred.lt("2018")
    names.loc[old] = rows.place[old].map(nearest)
    print(f"Estimated {names[old].count():,}/{old.sum():,} earlier neighborhoods")
    return names.fillna("Unknown")


def write(name, content):
    payload = gzip.compress(content, mtime=0)
    (OUT / name).write_bytes(payload)
    print(name, len(content), "bytes,", len(payload), "gzip")


def export():
    rows = pd.read_parquet(ROOT / "data/incidents.parquet").sort_values("occurred", kind="stable")
    placeholder = rows.intersection.eq("800 Block of Bryant St") & rows.occurred.lt("2018")
    coords = ["longitude", "latitude"]
    rows[coords] = rows[coords].round(4)
    rows.loc[placeholder.fillna(False), coords] = np.nan
    rows["place"] = rows.groupby(coords).ngroup().add(1).fillna(0).astype(int)
    places = rows[rows.place.ne(0)].groupby("place")[coords + ["intersection"]].last()
    places["intersection"] = places.intersection.astype("string").fillna("Unnamed intersection")
    areas, labels = pd.factorize(neighborhoods(rows, places), sort=True)
    kinds, descriptions = pd.factorize(rows.description.astype("string"), sort=True)
    minutes = rows.occurred.to_numpy(dtype="datetime64[m]").astype("int64")
    gaps = np.diff(minutes, prepend=minutes[0])
    if len(places) >= 65536 or gaps.max() >= 65536 or max(len(labels), len(descriptions)) > 256:
        raise ValueError("Snapshot exceeds column widths")
    if kinds.min() < 0 or areas.min() < 0 or rows.locked.isna().any():
        raise ValueError("Missing report code")
    meta = dict(start=int(minutes[0]), count=len(rows), areas=list(labels),
                descriptions=list(descriptions), places=[[0, 0, ""]] + places.values.tolist())
    OUT.mkdir(exist_ok=True, parents=True)
    write("index.gz", json.dumps(meta, separators=(",", ":")).encode())
    write("reports.gz", b"".join([
        gaps.astype("<u2").tobytes(), rows.place.to_numpy("<u2").tobytes(),
        areas.astype("u1").tobytes(), kinds.astype("u1").tobytes(),
        rows.locked.to_numpy("u1").tobytes(),
    ]))


if __name__ == "__main__":
    export()
