# Smash and grab

[Open the Streamlit app](https://smashandgrab.streamlit.app/) to see daily counts for the latest month and explore the last 12 months of thefts from vehicles in San Francisco. Hold Ctrl or ⌘ and scroll to zoom, drag to pan, and select a circle to see incidents near that intersection.

## Data sources

DataSF publishes [historical police reports](https://data.sf.gov/d/tmnf-yvry) and [reports from 2018 onward](https://data.sf.gov/d/wg3w-h783). The app uses historical records from 2003 through 2017 for thefts and attempted thefts from locked or unlocked vehicles. From 2018 onward it uses the Larceny - From Vehicle subcategory. Each incident number counts once across all years.

## Daily refresh

GitHub Actions rebuilds the full history at 11 a.m. Pacific to include late and amended reports. It also runs manually or when the updater or workflow changes on main. A successful run replaces incidents.parquet on the [data release](https://github.com/jefsal/smash-n-grab/releases/tag/data). If validation fails, the previous snapshot stays available.

## Project structure

- `app.py` renders the page and daily chart.
- `map_view.py` groups incidents by location and displays the interactive map and details.
- `update_data.py` fetches, deduplicates and validates reports. It stores the refresh time in the Parquet metadata.
- `data.py` caches incidents for an hour. It prefers a local snapshot, then the release, then the last 12 months directly from DataSF.
- `.github/workflows/update-data.yml` publishes the snapshot.

## Run

```bash
uv venv --python 3.12
source .venv/bin/activate
uv pip install -r requirements.txt
streamlit run app.py
```

Run `python update_data.py` to build an optional local snapshot at `data/incidents.parquet`. Remove that file to resume using the release.

For offline tests, install `uv pip install -r requirements-dev.txt` in the same environment and run `python -m pytest`.
