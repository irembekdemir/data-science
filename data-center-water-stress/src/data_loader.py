"""Loading and cleaning: data center locations + WRI Aqueduct 4.0 tables and basin geometries."""
from __future__ import annotations

import re
from pathlib import Path

import geopandas as gpd
import numpy as np
import pandas as pd

from .config import HYPERSCALERS, NO_DATA_VALUE, WGS84

BASIN_COLUMNS = [
    "bws_raw", "bws_score", "bws_cat", "bws_label",
    "bwd_cat", "gtd_cat", "drr_cat",
]


# --------------------------------------------------------------------------
# Generic helpers
# --------------------------------------------------------------------------
def _read_table(path: str | Path, layer: str | None = None) -> pd.DataFrame:
    """Read a CSV, or an attribute table from a vector file (.gdb/.gpkg/.shp), without geometry."""
    path = Path(path)
    if path.suffix.lower() == ".csv":
        return pd.read_csv(path, low_memory=False)
    gdf = gpd.read_file(path, layer=_pick_layer(path, layer), ignore_geometry=True)
    return pd.DataFrame(gdf)


def _pick_layer(path: Path, hint: str | None) -> str | None:
    """Pick a layer from a multi-layer source: exact name, else first layer containing the hint."""
    if path.suffix.lower() in {".csv", ".shp"}:
        return None
    import pyogrio

    layers = [name for name, _ in pyogrio.list_layers(path)]
    if hint is None:
        return layers[0]
    if hint in layers:
        return hint
    matches = [name for name in layers if hint.lower() in name.lower()]
    if not matches:
        raise ValueError(f"No layer matching '{hint}' in {path}. Available layers: {layers}")
    return matches[0]


def _find_column(df: pd.DataFrame, candidates: list[str]) -> str:
    lower = {c.lower(): c for c in df.columns}
    for cand in candidates:
        if cand.lower() in lower:
            return lower[cand.lower()]
    raise KeyError(f"None of {candidates} found. Columns: {list(df.columns)[:30]} ...")


def _clean_no_data(df: pd.DataFrame) -> pd.DataFrame:
    """Turn Aqueduct's -9999 no-data flag into NaN (keeps +9999 'extreme scarcity' raw values)."""
    df = df.copy()
    num_cols = df.select_dtypes(include="number").columns
    df[num_cols] = df[num_cols].replace(NO_DATA_VALUE, np.nan)
    label_cols = [c for c in df.columns if c.endswith("_label") or c.endswith("_l")]
    for col in label_cols:
        df[col] = df[col].replace({"No Data": np.nan, str(NO_DATA_VALUE): np.nan})
    return df


# --------------------------------------------------------------------------
# Data centers (OpenStreetMap via fetch_datacenters.py; IM3 atlas CSV also works)
# --------------------------------------------------------------------------
def classify_operator(operator: str | float, name: str | float) -> str:
    """Map free-text OSM operator/name to a hyperscaler label or 'Other / unknown'."""
    text = " ".join(str(x) for x in (operator, name) if isinstance(x, str))
    for label, pattern in HYPERSCALERS.items():
        if re.search(pattern, text, flags=re.IGNORECASE):
            return label
    return "Other / unknown"


def load_datacenters(csv_path: str | Path) -> gpd.GeoDataFrame:
    """Load a data center CSV as WGS84 points; drop rows without coordinates and duplicate OSM ids."""
    df = pd.read_csv(csv_path, low_memory=False)
    lat_col = _find_column(df, ["lat", "latitude"])
    lon_col = _find_column(df, ["lon", "lng", "longitude"])

    df = df.dropna(subset=[lat_col, lon_col])
    df = df[df[lat_col].between(-90, 90) & df[lon_col].between(-180, 180)]
    if "id" in df.columns:
        df = df.drop_duplicates(subset="id")

    for col in ("operator", "name", "state", "state_abb", "county", "type"):
        if col not in df.columns:
            df[col] = np.nan

    df["operator_group"] = [classify_operator(o, n) for o, n in zip(df["operator"], df["name"])]
    df["is_hyperscaler"] = df["operator_group"] != "Other / unknown"

    gdf = gpd.GeoDataFrame(
        df.reset_index(drop=True),
        geometry=gpd.points_from_xy(df[lon_col], df[lat_col]),
        crs=WGS84,
    )
    return gdf


# --------------------------------------------------------------------------
# Aqueduct 4.0 baseline annual (attributes)
# --------------------------------------------------------------------------
def load_baseline_table(path: str | Path, layer: str | None = "baseline_annual",
                        country: str = "USA") -> pd.DataFrame:
    """Baseline annual rows (one per basin x state x aquifer piece) for one country.

    Keeps area_km2 and name_1 (state) so the null model can weight by land area within states.
    """
    df = _clean_no_data(_read_table(path, layer))
    needed = ["pfaf_id", "gid_0", "name_1", "area_km2", "bws_cat"]
    missing = [c for c in needed if c not in df.columns]
    if missing:
        raise KeyError(f"Baseline table is missing columns {missing}. Is this the baseline annual file?")
    df = df[(df["gid_0"] == country) & df["pfaf_id"].notna()].copy()  # -9999 pfaf_id = no basin
    df["pfaf_id"] = df["pfaf_id"].astype("int64")
    keep = ["pfaf_id", "gid_1", "name_1", "area_km2"] + [c for c in BASIN_COLUMNS if c in df.columns]
    return df[[c for c in keep if c in df.columns]].reset_index(drop=True)


def basin_attributes(baseline: pd.DataFrame) -> pd.DataFrame:
    """One row per HydroBASIN level-6 sub-basin (bws is defined at basin level)."""
    cols = [c for c in BASIN_COLUMNS if c in baseline.columns]
    return baseline.groupby("pfaf_id", as_index=False)[cols].first()


# --------------------------------------------------------------------------
# Basin geometries (Aqueduct geodatabase layer OR HydroBASINS level 6 shapefile)
# --------------------------------------------------------------------------
def load_basin_geometries(path: str | Path, layer: str | None = None,
                          bbox: tuple[float, float, float, float] | None = None) -> gpd.GeoDataFrame:
    """Read polygons carrying a pfaf_id / PFAF_ID column, reprojected to WGS84."""
    path = Path(path)
    gdf = gpd.read_file(path, layer=_pick_layer(path, layer), bbox=bbox)
    pfaf_col = _find_column(gdf, ["pfaf_id", "PFAF_ID"])
    gdf = gdf[[pfaf_col, "geometry"]].rename(columns={pfaf_col: "pfaf_id"})
    gdf = gdf[gdf.geometry.notna() & ~gdf.geometry.is_empty & gdf["pfaf_id"].notna()]
    gdf = gdf[gdf["pfaf_id"] > 0]  # drop -9999 / 0 placeholder ids
    gdf["pfaf_id"] = gdf["pfaf_id"].astype("int64")
    if gdf.crs is None:
        gdf = gdf.set_crs(WGS84)
    return gdf.to_crs(WGS84)


# --------------------------------------------------------------------------
# Aqueduct 4.0 future annual projections
# --------------------------------------------------------------------------
FUTURE_PATTERN = re.compile(r"^(opt|bau|pes)(30|50|80)_ws_x_(r|c|l|s)$")


def load_future_table(path: str | Path, layer: str | None = "future_annual") -> pd.DataFrame:
    """Future water stress columns ({scenario}{year}_ws_x_{type}) per pfaf_id."""
    df = _clean_no_data(_read_table(path, layer))
    ws_cols = [c for c in df.columns if FUTURE_PATTERN.match(c)]
    if not ws_cols:
        raise KeyError("No future water stress columns like 'bau30_ws_x_c' found.")
    df = df[["pfaf_id"] + ws_cols].dropna(subset=["pfaf_id"])
    df["pfaf_id"] = df["pfaf_id"].astype("int64")
    return df.drop_duplicates(subset="pfaf_id").reset_index(drop=True)
