"""Synthetic end-to-end test: no real data needed. Run with `pytest -q`."""
from __future__ import annotations

import subprocess
import sys
from pathlib import Path

import geopandas as gpd
import numpy as np
import pandas as pd
import pytest
from shapely.geometry import box

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from src.config import STRESSED_MAIN  # noqa: E402
from src.data_loader import basin_attributes, load_baseline_table, load_datacenters  # noqa: E402
from src.inference import compare_stressed_share, state_stratified_null  # noqa: E402

# Four 1x1 degree basins in one state; only basin 4 (bws_cat=4) is stressed -> 25% of the land.
BASINS = {
    711111: (box(-112, 33, -111, 34), 0),
    711112: (box(-111, 33, -110, 34), 1),
    711113: (box(-112, 34, -111, 35), 2),
    711114: (box(-111, 34, -110, 35), 4),
}


@pytest.fixture()
def synthetic(tmp_path: Path) -> dict[str, Path]:
    rng = np.random.default_rng(0)
    gdf = gpd.GeoDataFrame({"pfaf_id": list(BASINS)}, geometry=[g for g, _ in BASINS.values()], crs="EPSG:4326")
    basins_path = tmp_path / "basins.gpkg"
    gdf.to_file(basins_path, layer="basins")

    baseline = pd.DataFrame({
        "pfaf_id": list(BASINS),
        "gid_0": "USA", "gid_1": "USA.3_1", "name_1": "Arizona",
        "area_km2": [10_000.0] * 4,
        "bws_raw": [0.05, 0.15, 0.3, 1.2],
        "bws_score": [0.5, 1.5, 2.5, 4.5],
        "bws_cat": [c for _, c in BASINS.values()],
        "bws_label": ["Low", "Low - Medium", "Medium - High", "Extremely High"],
    })
    # A no-data row that must be ignored.
    baseline.loc[len(baseline)] = [999999, "USA", "USA.3_1", "Arizona", 500.0, -9999, -9999, -9999, "No Data"]
    # A piece with no basin (pfaf_id = -9999) must be dropped, not crash the int cast.
    baseline.loc[len(baseline)] = [-9999, "USA", "USA.3_1", "Arizona", 50.0, 0.1, 1.0, 1, "Low"]
    baseline_path = tmp_path / "baseline.csv"
    baseline.to_csv(baseline_path, index=False)

    # 80 data centers: 60 in the stressed basin, 20 spread over the others.
    lon = np.r_[rng.uniform(-110.9, -110.1, 60), rng.uniform(-111.9, -110.1, 20)]
    lat = np.r_[rng.uniform(34.1, 34.9, 60), rng.uniform(33.1, 33.9, 20)]
    operators = ["Google LLC"] * 20 + ["Microsoft"] * 15 + [None] * 45
    dc = pd.DataFrame({"id": range(80), "lat": lat, "lon": lon, "state": "Arizona", "state_abb": "AZ",
                       "operator": operators, "name": "DC"})
    dc_path = tmp_path / "dc.csv"
    dc.to_csv(dc_path, index=False)

    future = pd.DataFrame({"pfaf_id": list(BASINS)})
    for scen in ("opt", "bau", "pes"):
        for yy in ("30", "50", "80"):
            future[f"{scen}{yy}_ws_x_c"] = [0, 3, 3, 4]
            future[f"{scen}{yy}_ws_x_r"] = [0.05, 0.5, 0.6, 1.5]
    future_path = tmp_path / "future.csv"
    future.to_csv(future_path, index=False)
    return {"dc": dc_path, "baseline": baseline_path, "basins": basins_path, "future": future_path,
            "out": tmp_path / "outputs"}


def test_loaders(synthetic):
    baseline = load_baseline_table(synthetic["baseline"])
    assert baseline["bws_cat"].isna().sum() == 1          # -9999 became NaN
    assert len(basin_attributes(baseline)) == 5
    dc = load_datacenters(synthetic["dc"])
    assert dc["is_hyperscaler"].sum() == 35
    assert set(dc["operator_group"]) == {"Google", "Microsoft", "Other / unknown"}


def test_null_model_detects_overrepresentation(synthetic):
    baseline = load_baseline_table(synthetic["baseline"])
    dc = pd.DataFrame({"state": ["Arizona"] * 100, "bws_cat": [4] * 75 + [0] * 25})
    res = state_stratified_null(dc, baseline, STRESSED_MAIN, n_iter=5_000)
    assert res.expected_share == pytest.approx(0.25)
    assert res.observed_share == pytest.approx(0.75)
    assert res.p_value < 0.001


def test_null_model_no_effect():
    baseline = pd.DataFrame({"name_1": ["X", "X"], "area_km2": [1.0, 1.0], "bws_cat": [4, 0]})
    dc = pd.DataFrame({"state": ["X"] * 200, "bws_cat": [4, 0] * 100})
    res = state_stratified_null(dc, baseline, STRESSED_MAIN, n_iter=5_000)
    assert res.p_value > 0.3


def test_group_comparison():
    df = pd.DataFrame({"g": ["a"] * 50 + ["b"] * 50, "is_stressed": [1.0] * 40 + [0.0] * 10 + [1.0] * 10 + [0.0] * 40})
    comp = compare_stressed_share(df, "g", "a", "b", n_boot=1_000, n_perm=1_000)
    assert comp.diff == pytest.approx(0.6)
    assert comp.ci_low > 0 and comp.p_value < 0.01


def test_end_to_end_cli(synthetic):
    cmd = [sys.executable, str(ROOT / "run_analysis.py"),
           "--datacenters", str(synthetic["dc"]),
           "--aqueduct-baseline", str(synthetic["baseline"]),
           "--basins", str(synthetic["basins"]),
           "--aqueduct-future", str(synthetic["future"]),
           "--n-iter", "2000", "--output-dir", str(synthetic["out"])]
    proc = subprocess.run(cmd, capture_output=True, text=True, cwd=ROOT)
    assert proc.returncode == 0, proc.stderr
    figures = {p.name for p in (synthetic["out"] / "figures").glob("*.png")}
    assert figures == {"map_datacenters_water_stress.png", "category_distribution.png", "null_model.png",
                       "operator_groups.png", "future_exposure.png"}
    table = pd.read_csv(synthetic["out"] / "tables" / "datacenters_with_water_stress.csv")
    assert table["pfaf_id"].notna().all()
    assert (table["pfaf_id"] == 711114).sum() == 60
