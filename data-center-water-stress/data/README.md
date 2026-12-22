# Data

Raw files are **not** committed (size + licenses). Download them into `data/raw/`:

```text
data/raw/
├── im3/
│   └── <IM3 atlas>.csv                  # PNNL IM3 Open Source Data Center Atlas (CSV)
└── aqueduct40/
    └── <unzipped Aqueduct 4.0 download>  # CSVs + geodatabase
```

## 1. IM3 Open Source Data Center Atlas (PNNL)

- Record: https://doi.org/10.57931/2550666 (OSTI ID 2550666)
- Download the **CSV** (point coordinates are in `lat` / `lon`, WGS84).
- Columns used: `id`, `lat`, `lon`, `state`, `state_abb`, `county`, `operator`, `name`, `type`.

## 2. WRI Aqueduct 4.0

- Page: https://www.wri.org/data/aqueduct-global-maps-40-data
- File: `aqueduct-4-0-water-risk-data.zip` → unzip into `data/raw/aqueduct40/`
- Data dictionary: https://github.com/wri/Aqueduct40/blob/master/data_dictionary_water-risk-atlas.md

You need three things from the download:

| Argument | What to point at | Required columns |
|---|---|---|
| `--aqueduct-baseline` | baseline **annual** table (CSV, or the geodatabase with `--baseline-layer`) | `pfaf_id`, `gid_0`, `name_1`, `area_km2`, `bws_cat` (+ `bws_raw`, `bws_label`) |
| `--aqueduct-future` | future **annual** table | `pfaf_id`, `bau30_ws_x_c`, ... |
| `--basins` | any polygon layer with `pfaf_id` (e.g., the baseline annual layer of the geodatabase) | `pfaf_id`, geometry |

To see the layers inside a geodatabase:

```bash
python -c "import pyogrio, sys; print(pyogrio.list_layers(sys.argv[1]))" data/raw/aqueduct40/<file>.gdb
```

For multi-layer files, the loaders take the exact layer name, or else the first layer whose name contains the hint (e.g., `baseline_annual`).

**Alternative basin polygons:** if your download has no geometry, use HydroBASINS level 6 for North America (`hybas_na_lev06_v1c.shp`, https://www.hydrosheds.org/products/hydrobasins). Its `PFAF_ID` matches Aqueduct's `pfaf_id`. For Alaska, add the Arctic file (`hybas_ar_lev06_v1c.shp`).

## No-data conventions (Aqueduct)

- `-9999` = no data → converted to `NaN`
- raw `9999` = extreme scarcity (supply nearly exhausted) → kept
- `bws_cat = -1` = *Arid & low water use*
