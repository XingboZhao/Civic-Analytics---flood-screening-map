# Smart Stormwater Hub — Brownsville Pilot

Option A "Two-Stage Zoom-to-Pilot" interactive web map for a project on NYC
urban stormwater flooding and a "Smart Stormwater Hub" pilot in Brownsville,
Brooklyn.

- **Stage 1 — Citywide screening (initial load):** light CARTO Positron
  basemap, all 262 DCP 2020 Neighborhood Tabulation Areas (NTAs), and the 5
  shortlisted candidate neighborhoods. Brownsville (BK1602) is the selected
  pilot (4 Parks, 11 COLP). The yellow shortlist is four Staten Island NTAs:
  Annadale–Huguenot–Prince's Bay–Woodrow (SI0304), New Dorp–Midland Beach
  (SI0202), Great Kills–Eltingville (SI0302), and Todt Hill–Emerson
  Hill–Lighthouse Hill–Manor Heights (SI0203). A collapsible story drawer summarizes the
  screening and carries the **Explore Brownsville Pilot** card.
- **Stage 2 — Brownsville pilot:** clicking Brownsville on the map, the stage
  tab, or the pilot card flies smoothly to Brownsville and switches to
  neighborhood-scale layers: modeled stormwater flood areas, NYC Parks
  Properties, City Owned and Leased Property (COLP), DEP Green
  Infrastructure, the approximate NYC DEP Brownsville South Cloudburst Hub
  boundary, the 4 proposed Smart Garden Hub sites (red markers sit outside
  the Cloudburst Hub boundary, green inside), and optional 2020 Census
  tracts. Every layer has a toggle, a legend, a MapLibre popup, and a detail
  card in the drawer.

## Run it

```bash
npm install
npm run dev:start
```

Open http://127.0.0.1:5173/.

`npm run dev:start` launches a **detached** Vite process on `127.0.0.1:5173`
(PID + logs under `.dev-server/`). Use that for day-to-day work so the server
keeps running after Cursor agent shells close. Useful companions:

```bash
npm run dev:status   # process / port / HTTP health
npm run dev:stop     # stop the detached server
npm run dev:restart  # stop then start
npm run dev          # foreground Vite (Ctrl+C stops it)
```

Production build: `npm run build`. The build writes a static site to `dist/`, with `index.html` at the site root and GeoJSON loaded from relative `./data/...` paths so it works on GitHub Pages or any static server.

## GitHub Pages

`index.html` stays in the repository root. GitHub Pages serves the **built** site, not the Vite source, because the map is a React app. Pushing to `main` runs `.github/workflows/pages.yml`, which builds the site and publishes `dist/`.

After the first push, open the repository **Settings → Pages** and set **Source** to **GitHub Actions** if it is not already. The map will be at:

https://xingbozhao.github.io/Civic-Analytics---flood-screening-map/

## Data

### Official team shapefiles

Convert the ArcGIS Pro layers in `GIS_layers/` to WGS84 GeoJSON:

```bash
.venv/bin/pip install -r scripts/requirements.txt
.venv/bin/python scripts/convert_shapefiles.py
# or: npm run convert:shapefiles
```

This writes official layers into `public/data/custom/`:

| Output | Source |
| --- | --- |
| `brownsville_boundary.geojson` | `Brownsville_Boundary.shp` |
| `cloudburst_hub_boundary.geojson` | `South_Cloudburst_Boundary.shp` (official; not approximate) |
| `colp_all_flood_exposed.geojson` | `ALL_COLP_BROWNSVILLE.shp` (11 flood-exposed COLP records) |
| `colp_final_separate.geojson` | `3_FINAL_COLP.shp` (3 separately analyzed sites) |
| `smart_hub_candidates.geojson` | 7 final sites: 4 community gardens + 1 open space + 2 vacant lots |

`Brownsville_All_Hub_Candidates.shp` currently contains the open-space polygon;
the conversion script assembles the full 7-site set from that file plus the
official COLP shapefiles using the team's non-overlapping accounting
(8 garden COLP parcels → 4 gardens; 3 remaining COLP sites counted separately).

### Supporting Open Data

`scripts/fetch_data.py` downloads, filters, simplifies, and writes
lightweight GeoJSON into `public/data/`. Queries are filtered server-side
(Brownsville pilot envelope or NTA code) before download. MapPLUTO stays
out of this build so the map stays fast.

Join ACS demographics onto the Brownsville tracts (population + median
household income from the 2020–2024 ACS 5-Year Estimates):

```bash
npm run fetch:acs
# or: python3 scripts/fetch_acs_demographics.py
```

Uses `CENSUS_API_KEY` from the environment or `.env` when available;
otherwise falls back to the public Census Reporter API.

```bash
python3 -m venv .venv
.venv/bin/pip install -r scripts/requirements.txt
.venv/bin/python scripts/fetch_data.py
```

| Output | Source |
| --- | --- |
| `public/data/ntas.geojson` | 2020 NTAs (`4hft-v355` map; tabular `9nt8-h7nd`) |
| `public/data/custom/candidate_neighborhoods.geojson` | Team shortlist matched to DCP 2020 NTAs |
| `public/data/brownsville_flood_zones.geojson` | NYC Stormwater Flood Maps (`9i7c-xyvv`), moderate flood with current sea levels, queried through the City ArcGIS Feature Service inside the pilot envelope and clipped to it |
| `public/data/brownsville_parks.geojson` | NYC Parks Properties (`enfh-gkve`) |
| `public/data/brownsville_colp.geojson` | COLP (`c2g8-ercv` geodatabase; tabular `fn4k-qyk2`) |
| `public/data/brownsville_green_infrastructure.geojson` | DEP Green Infrastructure (`h3ce-uahi` map; point layer `df32-vzax`) |
| `public/data/brownsville_census_tracts.geojson` | 2020 Census Tracts (`weqx-t5xr` map; tabular `63ge-mke6`) |
| `public/data/custom/cloudburst_hub_boundary.geojson` | Brownsville South Cloudburst Hub, approximate public envelope |
| `public/data/custom/smart_garden_hubs.geojson` | 4 proposed Smart Garden Hub sites, approximate points |

Several IDs in the brief are Socrata map/blob views rather than spatial
APIs: the mapped NTA, Green Infrastructure, and tract views, plus the COLP
geodatabase (`c2g8-ercv`) and Stormwater Flood Maps (`9i7c-xyvv`) zip
downloads. The script resolves each one to its underlying tabular dataset
or feature service and applies the same spatial filter, so the published
page and dataset stay the source of record.

Park and COLP features carry `flood_exposed`, `flood_share_planar`
(approximate planar share, not an engineering measurement), and
`in_cloudburst_hub` flags computed against the clipped flood layer and the
approximate hub envelope. Current run: 103 parks in the pilot envelope, 15
flood-exposed, 4 of them inside the hub envelope; 971 COLP points, 23
flood-exposed. Counts regenerate with the data, so they can shift when the
underlying Open Data changes.

## Replacing placeholder and approximate geometry

- **Flood layer:** if the ArcGIS feature service is unavailable, the script
  writes placeholder flood polygons and prints a note. To use the official
  layer, download https://data.cityofnewyork.us/download/9i7c-xyvv/application/zip,
  clip "Moderate Flood with Current Sea Levels" to Brownsville, and save it
  as `public/data/brownsville_flood_zones.geojson` with
  `flooding_category` values `Nuisance flooding (4 in to 1 ft)` and
  `Deep and contiguous flooding (1 ft and greater)`.
- **Cloudburst Hub boundary:** `cloudburst_hub_boundary.geojson` is an
  approximate envelope drawn from public DEP material (the Brownsville
  South one-pager and CB16 presentation streets). Replace its geometry with
  the official GIS boundary when DEP publishes one; keep
  `is_approximate` accurate.
- **Smart Garden Hub sites:** points sit at Betsy Head Park (outside the hub
  envelope; proposed expansion anchor), Floyd Patterson Ballfields, Osborn
  Playground, and Newport Playground. Confirm parcel and entrance locations
  with the team before design work. `outside_hub` is recomputed from the
  boundary on every data run.

## Project layout

- `src/App.jsx` — stage, layer-visibility, and selection state
- `src/map/MapView.jsx` — MapLibre map, fly-to transitions, popups, clicks
- `src/map/style.js` — overlay sources and layers over CARTO Positron
- `src/components/` — story drawer, layer controls, legend, detail card
- `src/lib/` — constants, data loading/summaries, formatting, selection text
- `scripts/fetch_data.py` — data pipeline (only Python dependency set)
