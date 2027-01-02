import json
import subprocess
import pandas as pd

rows = pd.read_parquet("../data/incidents.parquet")
year = rows.occurred.dt.year
end = rows.occurred.max().normalize()
checks = [
    (dict(period="all"), len(rows)),
    (dict(period="month"), int((rows.occurred >= end - pd.Timedelta(days=29)).sum())),
    (dict(period="2026"), int((year == 2026).sum())),
    (dict(period="2020", vehicle=1, time=3),
     int(((year == 2020) & rows.locked & (rows.occurred.dt.hour >= 18)).sum())),
    (dict(period="2022", vehicle=0, area="Mission"),
     int(((year == 2022) & ~rows.locked & (rows.neighborhood == "Mission")).sum())),
]
subprocess.run(["node", "tests/snapshot.mjs"], input=json.dumps(checks), text=True, check=True)
