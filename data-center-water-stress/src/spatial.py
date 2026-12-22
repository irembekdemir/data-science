"""Point-in-polygon assignment of data centers to HydroBASIN level-6 sub-basins."""
from __future__ import annotations

import geopandas as gpd
import pandas as pd

from .config import EQUAL_AREA_CRS


def assign_basins(datacenters: gpd.GeoDataFrame, basins: gpd.GeoDataFrame,
                  snap_distance_m: float = 5_000) -> gpd.GeoDataFrame:
    """Attach a pfaf_id to every data center.

    1. `within` join; a point on a shared border keeps its first match.
    2. Points that fall just outside every polygon (coastline, simplified borders)
       snap to the nearest basin within `snap_distance_m`; the rest stay NaN.
    """
    dc = datacenters.copy()
    dc["_row"] = range(len(dc))

    joined = gpd.sjoin(dc[["_row", "geometry"]], basins[["pfaf_id", "geometry"]],
                       how="left", predicate="within")
    joined = joined.drop_duplicates(subset="_row").set_index("_row")["pfaf_id"]
    dc["pfaf_id"] = dc["_row"].map(joined)
    dc["basin_match"] = pd.Series("within", index=dc.index).where(dc["pfaf_id"].notna())

    missing = dc["pfaf_id"].isna()
    if missing.any():
        left = dc.loc[missing, ["_row", "geometry"]].to_crs(EQUAL_AREA_CRS)
        right = basins[["pfaf_id", "geometry"]].to_crs(EQUAL_AREA_CRS)
        near = gpd.sjoin_nearest(left, right, how="left", max_distance=snap_distance_m)
        near = near.drop_duplicates(subset="_row").set_index("_row")["pfaf_id"]
        snapped = dc.loc[missing, "_row"].map(near)
        dc.loc[missing, "pfaf_id"] = snapped
        dc.loc[missing & dc["pfaf_id"].notna(), "basin_match"] = "nearest"

    dc["basin_match"] = dc["basin_match"].fillna("unmatched")
    dc["pfaf_id"] = dc["pfaf_id"].astype("Int64")
    return dc.drop(columns="_row")


def attach_basin_attributes(datacenters: gpd.GeoDataFrame, basin_attrs: pd.DataFrame) -> gpd.GeoDataFrame:
    """Left-join basin-level Aqueduct indicators onto data centers by pfaf_id."""
    attrs = basin_attrs.copy()
    attrs["pfaf_id"] = attrs["pfaf_id"].astype("Int64")
    return datacenters.merge(attrs, on="pfaf_id", how="left")


def datacenters_per_basin(datacenters: pd.DataFrame, top_n: int = 15) -> pd.DataFrame:
    """Basins hosting the most data centers, with their stress level and main states."""
    df = datacenters.dropna(subset=["pfaf_id"])
    grouped = df.groupby("pfaf_id").agg(
        n_datacenters=("pfaf_id", "size"),
        n_hyperscaler=("is_hyperscaler", "sum"),
        states=("state_abb", lambda s: ", ".join(sorted(s.dropna().astype(str).unique()))),
        bws_raw=("bws_raw", "first"),
        bws_label=("bws_label", "first"),
    )
    return grouped.sort_values("n_datacenters", ascending=False).head(top_n).reset_index()
