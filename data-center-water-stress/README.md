# Data Centers & Water Stress: Are US Data Centers Concentrated in Water-Stressed Basins?

A geospatial data science pipeline that places every known US data center into its **HydroBASIN level-6 sub-basin** and asks whether those sites face more water stress than chance would predict. Water stress comes from **WRI Aqueduct 4.0**, including its CMIP6 projections for 2030, 2050 and 2080.

> **Status:** pipeline complete and tested on synthetic data. The results section is filled in after running on the real datasets (see [Quickstart](#quickstart)).

## Why This Matters

The AI boom is driving rapid data center construction, and many facilities cool their servers with evaporating water. National totals look small, but water is a **local** resource: what matters is whether facilities sit in basins where demand already outstrips renewable supply. This project measures that exposure at the sub-basin level.

## Research Questions

1. **Exposure:** What share of US data centers sit in basins with *High*, *Extremely high* or *Arid & low water use* baseline water stress?
2. **Over-representation:** Is that share higher than if the same number of sites were placed at random **within the same states**?
3. **Operators:** Do hyperscalers (Google, Microsoft, AWS, Meta, Apple, Oracle) differ from other operators?
4. **Future:** How does stress around today's data centers change under three CMIP6 scenarios?

## Data

| Dataset | Role | Source | License |
|---|---|---|---|
| IM3 Open Source Data Center Atlas (PNNL) | Data center locations, operator, state | [doi.org/10.57931/2550666](https://doi.org/10.57931/2550666) | ODbL (derived from OpenStreetMap) |
| WRI Aqueduct 4.0 – baseline annual | Water stress (`bws_*`), depletion, drought, per basin × state piece with `area_km2` | [wri.org/data/aqueduct-global-maps-40-data](https://www.wri.org/data/aqueduct-global-maps-40-data) | CC BY 4.0 |
| WRI Aqueduct 4.0 – future annual | Projected water stress (`{opt,bau,pes}{30,50,80}_ws_x_{r,c}`) | same download | CC BY 4.0 |
| Basin polygons | Aqueduct geodatabase layer **or** HydroBASINS level 6 (`hybas_na_lev06_v1c`) | Aqueduct download / [hydrosheds.org](https://www.hydrosheds.org/products/hydrobasins) | — |

**Baseline water stress** = gross water demand ÷ available renewable surface and groundwater supply. Categories: Low (<10%), Low-medium (10–20%), Medium-high (20–40%), High (40–80%), Extremely high (>80%), plus *Arid & low water use*, which WRI advises treating as high priority.

Download instructions and expected file layout: [`data/README.md`](data/README.md).

## Method

```text
IM3 atlas (points) ──► clean & classify operators ──┐
                                                    ├──► point-in-polygon join ──► pfaf_id per data center
Basin polygons (pfaf_id) ───────────────────────────┘                    │
Aqueduct baseline (pfaf_id, state, area_km2, bws_cat) ───────────────────┤
                                                                         ▼
                     ┌───────────────────────────┬───────────────────────┬────────────────────────┐
               State-stratified null    Category distribution   Hyperscalers vs. others   Future exposure (CMIP6)
```

1. **Cleaning (`src/data_loader.py`):** drops rows without coordinates and duplicate OSM ids, maps free-text operators to hyperscaler groups with regex, and converts Aqueduct's `-9999` no-data flag to `NaN`. Raw `9999` values are kept, because they mean *extreme scarcity*, not missing data.
2. **Spatial join (`src/spatial.py`):** `within` join; points that fall just outside the polygons (coastlines, simplified borders) snap to the nearest basin within 5 km in an equal-area projection (EPSG:5070).
3. **Null model (`src/inference.py`):** under the null, a data center in state *s* lands in a stressed basin with probability *pₛ* = stressed land area ÷ total land area of *s* (from Aqueduct `area_km2`). Stressed counts are then `Binomial(nₛ, pₛ)` per state; summing 20,000 simulated draws gives the national null distribution and a one-sided p-value. This controls for *which states* data centers are in.
4. **Group comparison:** difference in stressed share between hyperscalers and others, with a bootstrap 95% CI and a two-sided permutation test.
5. **Future exposure (`src/future.py`):** joins `{scenario}{year}_ws_x_c` by `pfaf_id` and counts data centers whose basin becomes stressed.
6. **Sensitivity:** every headline number is computed for a *main* definition (High + Extremely high + Arid) and a *strict* one (High + Extremely high).

## Repository Structure

```text
data-center-water-stress/
├── README.md
├── requirements.txt
├── .gitignore
├── run_analysis.py            # CLI entry point: runs the full pipeline
├── data/
│   ├── README.md              # what to download and where to put it
│   └── raw/                   # downloaded files (git-ignored)
├── assets/                    # figures copied here for this README
├── src/
│   ├── __init__.py
│   ├── config.py              # categories, colors, scenarios, operator regexes
│   ├── data_loader.py         # IM3 + Aqueduct loaders, no-data handling
│   ├── spatial.py             # basin assignment, per-basin summaries
│   ├── inference.py           # null model, bootstrap & permutation tests
│   ├── future.py              # CMIP6 scenario exposure
│   └── visualize.py           # map and charts
└── tests/
    └── test_pipeline.py       # synthetic end-to-end tests (pytest)
```

## Quickstart

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt

# 1) run the tests (no downloads needed)
pytest -q

# 2) run on real data (paths depend on how you unzip; see data/README.md)
python run_analysis.py \
  --datacenters data/raw/im3/<atlas>.csv \
  --aqueduct-baseline data/raw/aqueduct40/<baseline_annual>.csv \
  --aqueduct-future   data/raw/aqueduct40/<future_annual>.csv \
  --basins            data/raw/aqueduct40/<geodatabase>.gdb --basins-layer baseline_annual
```

Outputs go to `outputs/tables/` (CSV) and `outputs/figures/` (PNG). Copy the figures you want to show into `assets/`.

## Results

*To be filled in after running on the real data.*

- Data centers analysed: **…** (basin match: … within, … snapped)
- In stressed basins (main definition): **…%**, against **…%** expected under the state-stratified null (ratio …, p = …)
- Strict definition: **…%** vs **…%**
- Hyperscalers vs others: **…%** vs **…%**, difference … [95% CI …], permutation p = …
- 2050, business as usual: **…%** of today's data centers in stressed basins (… newly stressed)

<!--
![Map](assets/map_datacenters_water_stress.png)
![Category distribution](assets/category_distribution.png)
![Null model](assets/null_model.png)
![Operator groups](assets/operator_groups.png)
![Future exposure](assets/future_exposure.png)
-->

## Limitations

- **Exposure, not impact.** Aqueduct measures how stressed a basin is, not how much water any facility withdraws. Being located in a stressed basin is not proof that the data center caused or worsened that stress.
- **Cities confound the null model.** Data centers follow people, power and fibre, and populated basins are stressed partly *because* of their own demand. The null controls for state but not for where people live inside a state; a population-weighted null is the natural next step.
- **Location coverage.** The IM3 atlas is built from OpenStreetMap; untagged or very new facilities are missing, and operator names are free text.
- **Cooling technology is unknown.** Air-cooled and water-cooled facilities are treated the same.
- **Scale.** HydroBASIN level 6 sub-basins are large; local aquifers or municipal systems can differ from basin averages.

## Future Work

- Population-weighted null model (e.g., census tracts).
- Facility-level water withdrawals from operator sustainability reports, as a ratio to basin supply.
- Extend beyond the US with a global data center dataset.

## Data Attribution

Data center locations: Mongird, K. et al., *IM3 Open Source Data Center Atlas*, PNNL (doi:10.57931/2550666), derived from © OpenStreetMap contributors (ODbL).
Water risk: Kuzma, S. et al. 2023. *Aqueduct 4.0: Updated decision-relevant global water risk indicators.* WRI. doi:10.46830/writn.23.00061 (CC BY 4.0). Source: WRI Aqueduct, accessed on [date].
