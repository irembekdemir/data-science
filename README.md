# Data Science

A collection of my data science work: independent end-to-end analysis projects. *(to be continued...)*

## 🏎️ Featured Project

### [F1 Stint & Lap Time Analysis](f1-stint-telemetry-analysis/)

An end-to-end pipeline built on real Formula 1 timing and weather data via [`FastF1`](https://docs.fastf1.dev/). It filters noisy race laps, compares tyre compounds with non-parametric inference and models lap times with regression.

- **Data cleaning:** merges lap timing with time-aligned weather data and removes pit, missing and anomalous laps
- **Inference:** bootstrap confidence intervals and permutation tests for compound lap-time differences
- **Modeling:** single-feature baseline vs. multivariate `Ridge` regression, with residual diagnostics
- **Key result (2024 Bahrain GP):** the multivariate model cut RMSE by **33%** (1.268s → 0.845s) and exposed a fuel-load confounder that makes HARD tyres look faster than SOFT in raw averages

<p align="center">
  <img src="f1-stint-telemetry-analysis/assets/tyre_degradation_curve.png" width="600" alt="Mean lap time vs. tyre age">
</p>

👉 Full write-up, results and how to run it: [`f1-stint-telemetry-analysis/README.md`](f1-stint-telemetry-analysis/README.md)


## 🗂️ Repository Structure

```text
.
├── README.md
├── f1-stint-telemetry-analysis/
    ├── run_analysis.py
    ├── requirements.txt
    ├── assets/
    └── src/
├── project-1
└── project-2
....
```

## ⚙️ Setup

**F1 project:** see its [Quickstart](f1-stint-telemetry-analysis/README.md#quickstart).

**Coursework notebooks:**

```bash
pip install numpy pandas matplotlib beautifulsoup4 requests jupyter
jupyter notebook
```

## 🛠️ Tools

Python · pandas · NumPy · scikit-learn · Matplotlib · SQLite · BeautifulSoup · FastF1 · Jupyter

## 📚 Acknowledgments

 The F1 project is an independent, non-commercial analysis; Formula 1 and related marks are trademarks of Formula One Licensing B.V.

---

**İrem Bekdemir** · Artificial Intelligence Engineering, Hacettepe University · [GitHub](https://github.com/irembekdemir)
