# Orbital Grid

Every publicly tracked object in Earth orbit on one interactive 3D globe: about 33,000
satellites, rocket bodies and pieces of debris, styled like a night-city tracking console.

**Live:** https://zedtlabs.dev/orbital-grid/

## What you can do

- Spin and zoom the globe. The day side glows cyan and the night side magenta, at the real
  sun angle for the time shown.
- Play time in real time or up to an hour per second, run it backwards, scrub the slider,
  or jump to a date. The slider reaches 14 days either side of the data date and is
  coloured by how accurate positions are at that point.
- Pick a guided view: Megaconstellations, Navigation, Geostationary, Debris clouds,
  Space stations or New this month.
- Filter by object type, group, orbit class or owner, or drag across the altitude or
  launch-year chart.
- Click any object for its live position (SGP4), orbit, ground track, launch site and
  catalog details. "Show launch family" lights up everything from the same launch, for
  example the 1,992 fragments of Fengyun-1C.
- Search by name or NORAD number. Press `?` for the legend and keyboard shortcuts.

## How it works

The page is a single `index.html` with no build step. It loads three.js r147 and
satellite.js 5.0.0 from jsDelivr, then two data files from this repo:

- `data.json`: one record per object, built from CelesTrak's public element sets (which
  come from the US Space Force catalog) and the CelesTrak satellite catalog.
- `land.json`: a dot grid of land and coastlines from Natural Earth, via `world-atlas`.

All 33,000 positions are worked out on the GPU every frame from each object's orbital
elements, using Kepler's equation plus the main effect of Earth's equatorial bulge (J2).
Measured against full SGP4 that stays within about 15 km, which is under a pixel at the
default zoom. The selected object's readout uses satellite.js's SGP4 directly.

## Accuracy

The data is a snapshot. Positions are good near its date and drift after that, mostly
along each orbit: about 20 km in the first few days, often 100 km or more for low,
busy objects like Starlink after two weeks. Orbit shapes and planes stay right for much
longer. `scripts/measure_drift.py` measures the real drift against newer data.

Classified objects are not in the public catalog, and debris carries its parent's launch
date because breakup dates are not recorded.

## Refreshing the data

Needs Python 3, `curl`, and Node only if you rebuild the land map.

```bash
scripts/fetch.sh raw
python3 scripts/build_data.py raw data.json
```

To rebuild `land.json`: `npm install world-atlas@2.0.2 topojson-client@3.1.0 d3-geo@3.1.1`,
then `node scripts/land.js land.json`.

To measure drift between an old `data.json` and a fresh download:

```bash
pip install sgp4
python3 scripts/measure_drift.py old-data.json report.json raw/gp/name_*.csv
```

CelesTrak updates every two hours and allows each query once per update, so please don't
fetch more often than that.

## Credits

Orbital elements and catalog: [CelesTrak](https://celestrak.org) (US Space Force data).
Map: [Natural Earth](https://www.naturalearthdata.com) via world-atlas.
Libraries: [three.js](https://threejs.org), [satellite.js](https://github.com/shashwatak/satellite-js).
