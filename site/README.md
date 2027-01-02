# Scroll map

Use Node 24 and uv. From the repository root, put the [release snapshot](https://github.com/jefsal/smash-n-grab/releases/tag/data) in `data/incidents.parquet` or run the existing updater. Then run

```sh
uv run export_site.py
cd site
npm ci
npm run dev
```

Run `npm run check && npm test && npm run build` in this directory. For a comparison against the original snapshot, run `uv run --with pandas --with pyarrow python tests/snapshot.py`.

Publish the contents of `dist/` at any static path. Serve the two data files as gzip files without an HTTP Content-Encoding header. The browser decompresses them. Map tiles come from OpenFreeMap. Export and rebuild after each refresh. CI checks the code without shipping a snapshot.

## Reading the map

Dates are San Francisco wall times. Periods end on the latest incident date. The chart keeps all years visible when selecting a period. Other filters apply across the chart. The newest weeks are incomplete. Midnight sometimes stands in for an unknown time.

Coordinates are rounded to four decimals. Unmapped totals include the likely placeholder at 800 Block of Bryant St before 2018. Earlier neighborhoods use the most common reported neighborhood at the same rounded location from 2018 onward. Otherwise the three nearest locations must agree and the closest must be within 100 metres. The rest stay unknown. Each export checks this estimate on newer reports by withholding the entire test location.
