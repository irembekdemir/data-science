# Data Centers & Water Stress: Are US Data Centers Concentrated in Water-Stressed Basins?

A geospatial data science pipeline that places **1,893 US data centers** from OpenStreetMap into their **HydroBASIN level-6 sub-basins** and asks whether those sites face more water stress than chance would predict. Water stress comes from **WRI Aqueduct 4.0**, including its CMIP6 projections for 2030, 2050 and 2080.

**Key finding:** 38.4% of data centers sit in basins with *High* or *Extremely high* baseline water stress. If the same facilities were placed at random within the same states, the expected share would be 25.0%: about **1.5×** over-representation (p < 0.001).

<p align="center">
  <img src="assets/map_datacenters_water_stress.png" width="800" alt="US data centers over Aqueduct baseline water stress">
</p>

## Why This Matters

The AI boom is driving rapid data center construction, and many facilities cool their servers with evaporating water. National totals look small, but water is a **local** resource: what matters is whether facilities sit in basins where demand already outstrips renewable supply. This project measures that exposure at the sub-basin level.

## Research Questions

1. **Exposure:** What share of US data centers sit in basins with *High*, *Extremely high* or *Arid & low water use* baseline water stress?
2. **Over-representation:** Is that share higher than if the same number of sites were placed at random **within the same states**?
3. **Operators:** Do hyperscalers (Google, Microsoft, AWS, Meta, Apple, Oracle) differ from other operators?
4. **Future:** How does stress around today's data centers change under three CMIP6 scenarios?

## Results

| | Observed | Expected (state-stratified null) | Ratio | p |
|---|---|---|---|---|
| **Strict:** High + Extremely high | **38.4%** | 25.0% (95% null interval 23.2–26.8%) | **1.53** | < 0.001 |
| **Main:** High + Extremely high + Arid | **38.6%** | 30.9% (95% null interval 29.2–32.8%) | **1.25** | < 0.001 |

*n = 1,893 data centers in 47 states; all 1,895 OSM sites matched a basin, 2 basins had no stress data.*

**1. Data centers are over-represented in highly stressed basins.** Under both definitions, the observed share falls far outside the null distribution.

<p align="center"><img src="assets/null_model.png" width="650" alt="State-stratified null model"></p>

**2. ...but they avoid arid, low-use land.** Adding the *Arid & low water use* category raises the expected share by 5.9 points but the observed share by only 0.2 points. Data centers are not in empty deserts. They are in basins where **existing demand is already high relative to supply**, which is typically near cities.

<p align="center"><img src="assets/category_distribution.png" width="650" alt="Observed vs expected share per stress category"></p>

**3. Hyperscalers are *less* exposed than other operators.** 33.2% of hyperscaler-tagged sites (n = 482) are in stressed basins, against 40.4% for other operators (n = 1,411). The difference is −7.2 points, with a 95% bootstrap CI of [−11.9, −2.2] and a permutation p of 0.006. Interpretation needs care: OSM tags many hyperscaler campuses building by building, so this group is dominated by a few large clusters (see Limitations).

<p align="center"><img src="assets/operator_groups.png" width="650" alt="Share in stressed basins by operator group"></p>

**4. Exposure grows under most future scenarios.** Share of today's data centers in High or Extremely high stress basins (strict definition):

| Scenario | Baseline | 2030 | 2050 | 2080 | Newly stressed by 2080 |
|---|---|---|---|---|---|
| Optimistic (SSP1 RCP2.6) | 38.4% | 42.2% | 46.6% | 48.3% | 191 |
| Business as usual (SSP3 RCP7.0) | 38.4% | 38.1% | 40.9% | 38.1% | 32 |
| Pessimistic (SSP5 RCP8.5) | 38.4% | 43.6% | 47.5% | 49.4% | 210 |

The pessimistic and optimistic pathways both push nearly half of current sites into high-stress basins by 2080. The business-as-usual pathway stays roughly flat, partly because some basins also move *out* of the high-stress categories. It is counterintuitive that the optimistic pathway sits so close to the pessimistic one and above business as usual. This may reflect differences in projected water demand between the SSP storylines rather than climate alone; it should be checked against the Aqueduct technical note before drawing conclusions.

<p align="center"><img src="assets/future_exposure.png" width="650" alt="Projected exposure under CMIP6 scenarios"></p>

## Data

| Dataset | Role | Source | License |
|---|---|---|---|
| OpenStreetMap via Overpass API | Data center locations (`telecom=data_center`, `building=data_center`), name, operator | [overpass-api.de](https://overpass-api.de), fetched by `fetch_datacenters.py` | ODbL |
| US Census cartographic boundaries (2023, 1:500k) | State for each data center | [census.gov](https://www2.census.gov/geo/tiger/GENZ2023/shp/) | Public domain |
| WRI Aqueduct 4.0 – baseline annual | Water stress (`bws_*`) per basin × state piece, with `area_km2` | [wri.org/data/aqueduct-global-maps-40-data](https://www.wri.org/data/aqueduct-global-maps-40-data) | CC BY 4.0 |
| WRI Aqueduct 4.0 – future annual | Projected water stress (`{opt,bau,pes}{30,50,80}_ws_x_{r,c}`) | same download | CC BY 4.0 |
| Aqueduct geodatabase (`baseline_annual` layer) | Basin polygons with `pfaf_id` | same download | CC BY 4.0 |

**Baseline water stress** = gross water demand ÷ available renewable surface and groundwater supply. Categories: Low (<10%), Low-medium (10–20%), Medium-high (20–40%), High (40–80%), Extremely high (>80%), plus *Arid & low water use*.

Download instructions and file layout: [`data/README.md`](data/README.md).

## Method

```text
OSM (Overpass) ──► fetch_datacenters.py ──► points + state ──┐
                                                             ├──► point-in-polygon join ──► pfaf_id per data center
Aqueduct basin polygons (pfaf_id) ───────────────────────────┘                    │
Aqueduct baseline (pfaf_id, state, area_km2, bws_cat) ────────────────────────────┤
                                                                                  ▼
                 ┌───────────────────────────┬────────────────────────┬─────────────────────────┐
           State-stratified null    Category distribution    Hyperscalers vs. others   Future exposure (CMIP6)
```

1. **Cleaning (`src/data_loader.py`):** drops rows without coordinates and duplicate OSM ids, maps free-text operators to hyperscaler groups with regex, and converts Aqueduct's `-9999` no-data flag to `NaN`. Raw `9999` values are kept, because they mean *extreme scarcity*, not missing data. Pieces with no basin id are dropped.
2. **Spatial join (`src/spatial.py`):** `within` join; points that fall just outside the polygons snap to the nearest basin within 5 km in an equal-area projection (EPSG:5070).
3. **Null model (`src/inference.py`):** under the null, a data center in state *s* lands in a stressed basin with probability *pₛ* = stressed land area ÷ total land area of *s*. Stressed counts are then `Binomial(nₛ, pₛ)` per state; summing 20,000 simulated draws gives the national null distribution and a one-sided p-value.
4. **Group comparison:** difference in stressed share between hyperscalers and others, with a bootstrap 95% CI and a two-sided permutation test.
5. **Future exposure (`src/future.py`):** joins `{scenario}{year}_ws_x_c` by `pfaf_id` and counts data centers whose basin becomes stressed.

## Repository Structure

```text
data-center-water-stress/
├── README.md
├── requirements.txt
├── .gitignore
├── fetch_datacenters.py       # Step 1: download data center locations from OSM
├── run_analysis.py            # Step 2: run the full pipeline
├── data/
│   ├── README.md              # what to download and where to put it
│   └── raw/                   # downloaded files (git-ignored)
├── assets/                    # figures used in this README
├── src/
│   ├── config.py              # categories, colors, scenarios, operator regexes
│   ├── data_loader.py         # OSM + Aqueduct loaders, no-data handling
│   ├── spatial.py             # basin assignment, per-basin summaries
│   ├── inference.py           # null model, bootstrap & permutation tests
│   ├── future.py              # CMIP6 scenario exposure
│   └── visualize.py           # map and charts
└── tests/
    └── test_pipeline.py       # synthetic end-to-end tests (pytest)
```

## Quickstart

```bash
pip install -r requirements.txt
pytest -q                                   # synthetic tests, no downloads needed

python fetch_datacenters.py                 # -> data/raw/osm/osm_datacenters.csv
# download + unzip Aqueduct 4.0 into data/raw/aqueduct40/ (see data/README.md), then:
AQ=data/raw/aqueduct40/Aqueduct40_waterrisk_download_Y2023M07D05
python run_analysis.py \
  --datacenters data/raw/osm/osm_datacenters.csv \
  --aqueduct-baseline $AQ/CVS/Aqueduct40_baseline_annual_y2023m07d05.csv \
  --aqueduct-future   $AQ/CVS/Aqueduct40_future_annual_y2023m07d05.csv \
  --basins            $AQ/GDB/Aq40_Y2023D07M05.gdb --basins-layer baseline_annual
```

Outputs go to `outputs/tables/` (CSV) and `outputs/figures/` (PNG). The Aqueduct download is large; running in Google Colab avoids downloading it locally.

## Limitations

- **Exposure, not impact.** Aqueduct measures how stressed a basin is, not how much water any facility withdraws. Being located in a stressed basin is not proof that a data center caused or worsened that stress.
- **Cities confound the null model.** Data centers follow people, power and fibre, and populated basins are stressed partly *because* of their own demand. The null controls for state but not for where people live inside a state, so part of the 1.5× effect may be an "urban basin" effect. A population-weighted null is the natural next step.
- **Sites are not independent.** OSM often maps one campus as several buildings, so clustered sites share a basin. This makes confidence intervals and p-values optimistic, especially for the hyperscaler comparison. Aggregating to campuses (e.g., spatial clustering within ~1 km) would give a more conservative test.
- **OSM coverage and tags.** Untagged or very new facilities are missing, and `operator` is free text; regex matching can miss or mislabel operators.
- **Cooling technology is unknown.** Air-cooled and water-cooled facilities are treated the same.
- **Scale.** HydroBASIN level 6 sub-basins are large; local aquifers or municipal systems can differ from basin averages.

## Future Work

- Population-weighted null model (census tracts) to separate the "data center" effect from the "city" effect.
- Campus-level clustering before testing.
- Facility-level water withdrawals from operator sustainability reports, as a ratio to basin supply.

## Data Attribution

Data center locations: © OpenStreetMap contributors (ODbL), via the Overpass API. State boundaries: US Census Bureau, 2023 Cartographic Boundary Files.
Water risk: Kuzma, S. et al. 2023. *Aqueduct 4.0: Updated decision-relevant global water risk indicators.* WRI. doi:10.46830/writn.23.00061 (CC BY 4.0).
