# Smash and grab

[Open the Streamlit app](https://smashandgrab.streamlit.app/) to explore reported thefts from vehicles in San Francisco since 2003. Hold Ctrl or ⌘ and scroll to zoom, drag to pan, and select a circle to see the reports near that intersection.

## Exploring the reports

Citywide figures compare the latest 12 months with the preceding 12 months and the busiest completed calendar year. Time ranges end on the latest incident date. Filter by police district and vehicle lock status, or drag across the monthly history to set custom dates. The history keeps the full time axis while the other charts follow the selection.

The current month is dimmed because reports arrive late. The dashed line marks the switch between datasets in January 2018. Counts differ by about 6% in overlapping months. Midnight can stand in for unknown times. Rankings exclude Out of SF and use neighborhoods for selections starting in 2018 or later.

## Data sources

DataSF publishes [historical police reports](https://data.sf.gov/d/tmnf-yvry) and [reports from 2018 onward](https://data.sf.gov/d/wg3w-h783). The app uses historical records from 2003 through 2017 for thefts and attempted thefts from locked or unlocked vehicles. From 2018 onward it uses the Larceny - From Vehicle subcategory. Each incident number counts once across all years.

## Daily refresh

GitHub Actions rebuilds the full history at 11 a.m. Pacific to include late and amended reports. It also runs manually or when the updater or workflow changes on main. A successful run replaces incidents.parquet on the [data release](https://github.com/jefsal/smash-n-grab/releases/tag/data). If validation fails, the previous snapshot stays available.

## Project structure

- `app.py` renders the page and its filters.
- `map_view.py` groups incidents by location and displays the interactive map and details.
- `reports.py` filters incidents and calculates the citywide figures.
- `charts.py` aggregates reports for the monthly history, selected timeline, weekday and hour heatmap, and location rankings.
- `static/` contains the Geist and Geist Mono variable fonts from Vercel and their SIL Open Font License.
- `update_data.py` fetches, deduplicates and validates reports. It stores the refresh time in the Parquet metadata.
- `data.py` caches incidents for an hour. It prefers a local snapshot, then the release, then the last 12 months directly from DataSF.
- `.github/workflows/update-data.yml` publishes the snapshot.

## Self-host

From a checkout with Docker Compose, run `docker compose up -d --build --pull never` and open [localhost:8501](http://localhost:8501). See the [self-hosting guide](docs/self-hosting.md) for updates, public access and monitoring.

## Run

```bash
uv venv --python 3.12
source .venv/bin/activate
uv pip install -r requirements.txt
streamlit run app.py
```

Run `python update_data.py` to build an optional local snapshot at `data/incidents.parquet`. Remove that file to resume using the release.

For offline tests, install `uv pip install -r requirements-dev.txt` in the same environment and run `python -m pytest`.

## Scroll map

The [static site](site/README.md) tells the story of the reports as you scroll, then lets you explore the full snapshot in the browser. It builds separately from Streamlit.
