"""Data centers x water stress: end-to-end pipeline.

Example:
    python run_analysis.py \
        --datacenters data/raw/osm/osm_datacenters.csv \
        --aqueduct-baseline data/raw/aqueduct40/baseline_annual.csv \
        --aqueduct-future data/raw/aqueduct40/future_annual.csv \
        --basins data/raw/aqueduct40/Aq40.gdb --basins-layer baseline_annual
"""
from __future__ import annotations

import argparse
from pathlib import Path

from src.config import CONUS_BBOX, STRESSED_MAIN, STRESSED_STRICT
from src.data_loader import (
    basin_attributes, load_baseline_table, load_basin_geometries, load_datacenters, load_future_table,
)
from src.future import future_exposure, raw_stress_change
from src.inference import (
    add_stress_flag, category_distribution, compare_stressed_share, state_stratified_null,
)
from src.spatial import assign_basins, attach_basin_attributes, datacenters_per_basin
from src import visualize as viz


def parse_args() -> argparse.Namespace:
    p = argparse.ArgumentParser(description="Are US data centers concentrated in water-stressed basins?")
    p.add_argument("--datacenters", required=True, help="Data center CSV with lat, lon, state (from fetch_datacenters.py)")
    p.add_argument("--aqueduct-baseline", required=True,
                   help="Aqueduct 4.0 baseline annual table (.csv, or .gdb/.gpkg with --baseline-layer)")
    p.add_argument("--baseline-layer", default="baseline_annual")
    p.add_argument("--basins", required=True,
                   help="Polygons with pfaf_id/PFAF_ID: Aqueduct .gdb layer or HydroBASINS lev06 .shp")
    p.add_argument("--basins-layer", default=None, help="Layer name inside --basins (if multi-layer)")
    p.add_argument("--aqueduct-future", default=None, help="Aqueduct 4.0 future annual table (optional)")
    p.add_argument("--future-layer", default="future_annual")
    p.add_argument("--n-iter", type=int, default=20_000, help="Null-model simulations")
    p.add_argument("--output-dir", default="outputs")
    p.add_argument("--seed", type=int, default=42)
    return p.parse_args()


def main() -> None:
    args = parse_args()
    out = Path(args.output_dir)
    (out / "tables").mkdir(parents=True, exist_ok=True)
    (out / "figures").mkdir(parents=True, exist_ok=True)

    # 1. Load -----------------------------------------------------------------
    dc = load_datacenters(args.datacenters)
    baseline = load_baseline_table(args.aqueduct_baseline, layer=args.baseline_layer)
    attrs = basin_attributes(baseline)
    basins = load_basin_geometries(args.basins, layer=args.basins_layer,
                                   bbox=(-180.0, 15.0, -60.0, 72.0))  # US incl. Alaska & Hawaii
    print(f"Data centers loaded: {len(dc):,} | US basin-state pieces: {len(baseline):,} "
          f"| basins with attributes: {len(attrs):,} | basin polygons: {len(basins):,}")

    # 2. Spatial join ---------------------------------------------------------
    dc = assign_basins(dc, basins)
    dc = attach_basin_attributes(dc, attrs)
    dc = add_stress_flag(dc, STRESSED_MAIN)
    print("Basin match:", dc["basin_match"].value_counts().to_dict())
    print(f"Data centers with a known bws category: {dc['bws_cat'].notna().sum():,}")

    dc.drop(columns="geometry").to_csv(out / "tables" / "datacenters_with_water_stress.csv", index=False)
    datacenters_per_basin(dc).to_csv(out / "tables" / "top_basins.csv", index=False)

    # 3. Null model -----------------------------------------------------------
    results = {}
    for name, cats in {"main (High + Extremely high + Arid)": STRESSED_MAIN,
                       "strict (High + Extremely high)": STRESSED_STRICT}.items():
        res = state_stratified_null(dc, baseline, cats, n_iter=args.n_iter, seed=args.seed)
        results[name] = res
        print(f"\n[Null model — {name}] n={res.n_datacenters:,} in {res.n_states} states")
        print(f"  observed {res.observed_share:.1%} | expected {res.expected_share:.1%} "
              f"(95% null interval {res.null_ci_low:.1%}–{res.null_ci_high:.1%}) | "
              f"ratio {res.ratio:.2f} | one-sided p = {res.p_value:.4f}")
        if res.unmatched_states:
            print(f"  unmatched states (excluded): {res.unmatched_states}")
    main_res = results["main (High + Extremely high + Arid)"]
    main_res.by_state.to_csv(out / "tables" / "null_model_by_state.csv", index=False)

    dist = category_distribution(dc, baseline)
    dist.to_csv(out / "tables" / "category_distribution.csv", index=False)

    # 4. Hyperscalers vs. others ---------------------------------------------
    comp = None
    try:
        comp = compare_stressed_share(dc, "is_hyperscaler", True, False, seed=args.seed)
        print(f"\n[Hyperscalers vs others] {comp.share_a:.1%} (n={comp.n_a}) vs {comp.share_b:.1%} "
              f"(n={comp.n_b}) | diff {comp.diff:+.1%} [{comp.ci_low:+.1%}, {comp.ci_high:+.1%}] "
              f"| permutation p = {comp.p_value:.4f}")
    except ValueError as err:
        print(f"\n[Hyperscalers vs others] skipped: {err}")

    # 5. Future projections ---------------------------------------------------
    fut_table = None
    if args.aqueduct_future:
        future = load_future_table(args.aqueduct_future, layer=args.future_layer)
        fut_table = future_exposure(dc, future, STRESSED_STRICT)
        fut_table.to_csv(out / "tables" / "future_exposure.csv", index=False)
        raw_stress_change(dc, future).to_csv(out / "tables" / "basin_stress_change_bau2050.csv", index=False)
        print("\n[Future, strict definition]")
        print(fut_table.to_string(index=False, formatters={"share_stressed": "{:.1%}".format}))

    # 6. Figures ----------------------------------------------------------------
    conus_basins = basins.cx[CONUS_BBOX[0]:CONUS_BBOX[2], CONUS_BBOX[1]:CONUS_BBOX[3]]
    viz.plot_map(conus_basins, attrs, dc, out / "figures" / "map_datacenters_water_stress.png")
    viz.plot_category_distribution(dist, out / "figures" / "category_distribution.png")
    viz.plot_null_distribution(main_res, out / "figures" / "null_model.png")
    viz.plot_group_comparison(dc, "operator_group", out / "figures" / "operator_groups.png", comparison=comp)
    if fut_table is not None:
        viz.plot_future_exposure(fut_table, out / "figures" / "future_exposure.png")
    print(f"\nTables and figures written to {out.resolve()}")


if __name__ == "__main__":
    main()
