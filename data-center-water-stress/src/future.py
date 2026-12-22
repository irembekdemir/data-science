"""How does water stress around today's data centers change under CMIP6 scenarios?"""
from __future__ import annotations

import pandas as pd

from .config import BASELINE_YEAR_LABEL, FUTURE_YEARS, SCENARIOS


def future_exposure(datacenters: pd.DataFrame, future: pd.DataFrame,
                    stressed_cats: frozenset[int]) -> pd.DataFrame:
    """Share of data centers in stressed basins: baseline vs. each scenario x milestone year.

    Columns: scenario, year, n, share_stressed, newly_stressed (not stressed at baseline,
    stressed in that projection). Future categories come from `{scen}{yy}_ws_x_c`.
    """
    dc = datacenters.dropna(subset=["pfaf_id", "bws_cat"]).copy()
    dc["pfaf_id"] = dc["pfaf_id"].astype("int64")
    merged = dc.merge(future, on="pfaf_id", how="left")
    base_stressed = merged["bws_cat"].isin(stressed_cats)

    rows = []
    for scen in SCENARIOS:
        rows.append({"scenario": scen, "year": BASELINE_YEAR_LABEL, "n": len(merged),
                     "share_stressed": base_stressed.mean(), "newly_stressed": 0})
        for code, year in FUTURE_YEARS.items():
            col = f"{scen}{code}_ws_x_c"
            if col not in merged.columns:
                continue
            valid = merged[col].notna()
            fut_stressed = merged.loc[valid, col].isin(stressed_cats)
            rows.append({
                "scenario": scen,
                "year": year,
                "n": int(valid.sum()),
                "share_stressed": float(fut_stressed.mean()),
                "newly_stressed": int((fut_stressed & ~base_stressed[valid]).sum()),
            })
    return pd.DataFrame(rows)


def raw_stress_change(datacenters: pd.DataFrame, future: pd.DataFrame,
                      scenario: str = "bau", year_code: str = "50") -> pd.DataFrame:
    """Per-basin change in raw water stress (future - baseline) for basins hosting data centers."""
    col = f"{scenario}{year_code}_ws_x_r"
    dc = datacenters.dropna(subset=["pfaf_id", "bws_raw"]).copy()
    dc["pfaf_id"] = dc["pfaf_id"].astype("int64")
    per_basin = dc.groupby("pfaf_id").agg(n_datacenters=("pfaf_id", "size"), bws_raw=("bws_raw", "first"))
    per_basin = per_basin.join(future.set_index("pfaf_id")[[col]], how="left")
    per_basin = per_basin.rename(columns={col: "future_raw"})
    per_basin["delta"] = per_basin["future_raw"] - per_basin["bws_raw"]
    return per_basin.reset_index().sort_values("n_datacenters", ascending=False)
