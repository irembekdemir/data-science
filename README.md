# Data Science

A collection of my data science work: independent end-to-end analysis projects. *(to be continued...)*

## 🏎️ F1 Stint & Lap Time Analysis

[`f1-stint-telemetry-analysis/`](f1-stint-telemetry-analysis/)

An end-to-end pipeline built on real Formula 1 timing and weather data via [`FastF1`](https://docs.fastf1.dev/). It filters noisy race laps, compares tyre compounds with non-parametric inference and models lap times with regression.

- **Data cleaning:** merges lap timing with time-aligned weather data and removes pit, missing and anomalous laps
- **Inference:** bootstrap confidence intervals and permutation tests for compound lap-time differences
- **Modeling:** single-feature baseline vs. multivariate `Ridge` regression, with residual diagnostics
- **Key result (2024 Bahrain GP):** the multivariate model cut RMSE by **33%** (1.268s → 0.845s) and exposed a fuel-load confounder that makes HARD tyres look faster than SOFT in raw averages

<p align="center">
  <img src="f1-stint-telemetry-analysis/assets/tyre_degradation_curve.png" width="600" alt="Mean lap time vs. tyre age">
</p>

👉 Full write-up, results and how to run it: [`f1-stint-telemetry-analysis/README.md`](f1-stint-telemetry-analysis/README.md)

## 💧 Data Centers & Water Stress

[`data-center-water-stress/`](data-center-water-stress/)

A geospatial pipeline that places 1,893 US data centers from OpenStreetMap into their river sub-basins and tests whether they are concentrated in water-stressed basins, using [WRI Aqueduct 4.0](https://www.wri.org/data/aqueduct-global-maps-40-data) at the HydroBASIN level-6 scale.

- **Spatial join:** assigns each data center to its sub-basin (point-in-polygon, with nearest-basin snapping in an equal-area projection)
- **Inference:** a state-stratified null model compares the observed share with random sites in the same states; bootstrap and permutation tests compare hyperscalers with other operators
- **Future exposure:** tracks today's data center basins under three CMIP6 scenarios for 2030, 2050 and 2080
- **Key result:** **38.4%** of data centers sit in High or Extremely high water-stress basins, against **25.0%** expected within the same states (**1.5×**, p < 0.001). Under the pessimistic scenario the share rises to **49.4%** by 2080

<p align="center">
  <img src="data-center-water-stress/assets/map_datacenters_water_stress.png" width="700" alt="US data centers over Aqueduct baseline water stress">
</p>

👉 Method, results and limitations: [`data-center-water-stress/README.md`](data-center-water-stress/README.md)

## 🗂️ Repository Structure

```text
.
├── README.md
├── f1-stint-telemetry-analysis/
│   ├── run_analysis.py
│   ├── requirements.txt
│   ├── assets/
│   └── src/
└── data-center-water-stress/
    ├── fetch_datacenters.py
    ├── run_analysis.py
    ├── requirements.txt
    ├── data/
    ├── assets/
    ├── src/
    └── tests/
```

## ⚙️ Setup

Both projects share one virtual environment at the repository root:

```bash
python3 -m venv .venv
source .venv/bin/activate          # Windows: .venv\Scripts\activate
pip install -r f1-stint-telemetry-analysis/requirements.txt \
            -r data-center-water-stress/requirements.txt
```

Then follow each project's own Quickstart:
[F1](f1-stint-telemetry-analysis/README.md#quickstart) ·
[Data Centers & Water Stress](data-center-water-stress/README.md#quickstart)

## 🛠️ Tools

Python · pandas · NumPy · scikit-learn · GeoPandas · Shapely · Matplotlib · FastF1 · pytest

## 📚 Acknowledgments

- The F1 project is an independent, non-commercial analysis; Formula 1 and related marks are trademarks of Formula One Licensing B.V.
- Water risk data: WRI Aqueduct 4.0 (CC BY 4.0). Data center locations: © OpenStreetMap contributors (ODbL).

---

**İrem Bekdemir** · Artificial Intelligence Engineering, Hacettepe University · [GitHub](https://github.com/irembekdemir)