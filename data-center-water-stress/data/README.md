# Data

Raw files are **not** committed (size + licenses). They go into `data/raw/`:

```text
data/raw/
├── osm/
│   └── osm_datacenters.csv                          # created by fetch_datacenters.py
└── aqueduct40/
    └── Aqueduct40_waterrisk_download_Y2023M07D05/   # unzipped Aqueduct 4.0 download
        ├── CVS/
        │   ├── Aqueduct40_baseline_annual_y2023m07d05.csv
        │   └── Aqueduct40_future_annual_y2023m07d05.csv
        └── GDB/
            └── Aq40_Y2023D07M05.gdb                  # layer used for polygons: baseline_annual
```

## 1. Data center locations (OpenStreetMap)

```bash
python fetch_datacenters.py
```

The script queries the Overpass API for features tagged `telecom=data_center` or `building=data_center` inside the US. It uses the point itself or the centroid of a mapped building, then adds the state from the US Census 2023 cartographic boundary file (1:500k).

Output columns: `id`, `lat`, `lon`, `name`, `operator`, `type`, `state`, `state_abb`.

If the servers are busy (HTTP 429), the script retries; otherwise wait a few minutes and run it again.

## 2. WRI Aqueduct 4.0

- Page: https://www.wri.org/data/aqueduct-global-maps-40-data
- File: `aqueduct-4-0-water-risk-data.zip`, unzipped into `data/raw/aqueduct40/`
- Data dictionary: https://github.com/wri/Aqueduct40/blob/master/data_dictionary_water-risk-atlas.md

In Colab, download it on the server instead of locally:

```bash
mkdir -p data/raw/aqueduct40
wget -q -O data/raw/aqueduct40/aq.zip https://files.wri.org/aqueduct/aqueduct-4-0-water-risk-data.zip
unzip -q data/raw/aqueduct40/aq.zip -d data/raw/aqueduct40 && rm data/raw/aqueduct40/aq.zip
```

| Argument | File | Required columns |
|---|---|---|
| `--aqueduct-baseline` | `CVS/Aqueduct40_baseline_annual_*.csv` | `pfaf_id`, `gid_0`, `name_1`, `area_km2`, `bws_cat` (+ `bws_raw`, `bws_label`) |
| `--aqueduct-future` | `CVS/Aqueduct40_future_annual_*.csv` | `pfaf_id`, `bau30_ws_x_c`, ... |
| `--basins` + `--basins-layer baseline_annual` | `GDB/Aq40_*.gdb` | `pfaf_id`, geometry |

## No-data conventions (Aqueduct)

- `-9999` = no data → converted to `NaN` (rows without a basin id are dropped)
- raw `9999` = extreme scarcity (supply nearly exhausted) → kept
- `bws_cat = -1` = *Arid & low water use*
