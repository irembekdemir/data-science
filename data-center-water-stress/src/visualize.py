"""Static portfolio figures (PNG). Colors: Aqueduct sequential ramp for stress, fixed categorical slots for series."""
from __future__ import annotations

from pathlib import Path

import geopandas as gpd
import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402
from matplotlib.patches import Patch  # noqa: E402

from .config import (  # noqa: E402
    BWS_CATEGORIES, BWS_COLORS, BWS_ORDER, CONUS_BBOX, GRID_COLOR, INK_PRIMARY,
    INK_SECONDARY, NO_DATA_COLOR, SCENARIO_COLORS, SCENARIOS,
)
from .inference import GroupComparison, NullModelResult  # noqa: E402

OBSERVED_COLOR = "#257de0"   # categorical slot 1
EXPECTED_COLOR = "#f47230"   # categorical slot 2


def _style(ax: plt.Axes) -> None:
    for side in ("top", "right"):
        ax.spines[side].set_visible(False)
    for side in ("left", "bottom"):
        ax.spines[side].set_color(GRID_COLOR)
    ax.tick_params(colors=INK_SECONDARY, labelsize=9)
    ax.yaxis.label.set_color(INK_SECONDARY)
    ax.xaxis.label.set_color(INK_SECONDARY)
    ax.title.set_color(INK_PRIMARY)
    ax.set_axisbelow(True)


def _save(fig: plt.Figure, path: Path) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(path, dpi=200, bbox_inches="tight", facecolor="white")
    plt.close(fig)
    return path


def plot_map(basins: gpd.GeoDataFrame, basin_attrs: pd.DataFrame,
             datacenters: gpd.GeoDataFrame, out: Path) -> Path:
    """Contiguous-US basins colored by baseline water stress, data centers on top."""
    g = basins.merge(basin_attrs[["pfaf_id", "bws_cat"]], on="pfaf_id", how="left")
    g["color"] = g["bws_cat"].map(BWS_COLORS).fillna(NO_DATA_COLOR)
    xmin, ymin, xmax, ymax = CONUS_BBOX
    dc = datacenters.cx[xmin:xmax, ymin:ymax]

    fig, ax = plt.subplots(figsize=(11, 6.5))
    g.plot(ax=ax, color=g["color"], edgecolor="white", linewidth=0.15)
    dc.plot(ax=ax, color=INK_PRIMARY, markersize=9, edgecolor="white", linewidth=0.4, zorder=3)
    ax.set_xlim(xmin, xmax)
    ax.set_ylim(ymin, ymax)
    ax.set_axis_off()

    handles = [Patch(facecolor=BWS_COLORS[c], edgecolor="none", label=BWS_CATEGORIES[c]) for c in BWS_ORDER]
    handles.append(Patch(facecolor=NO_DATA_COLOR, edgecolor="none", label="No data"))
    handles.append(plt.Line2D([], [], marker="o", linestyle="", markerfacecolor=INK_PRIMARY,
                              markeredgecolor="white", markersize=6, label=f"Data center (n={len(dc):,})"))
    leg = ax.legend(handles=handles, loc="lower left", frameon=False, fontsize=8.5,
                    title="Baseline water stress", title_fontsize=9)
    for text in leg.get_texts():
        text.set_color(INK_SECONDARY)
    ax.set_title("US data centers over WRI Aqueduct 4.0 baseline water stress (HydroBASIN level 6)",
                 loc="left", fontsize=12, color=INK_PRIMARY)
    return _save(fig, out)


def plot_category_distribution(dist: pd.DataFrame, out: Path) -> Path:
    """Observed share of data centers per stress category vs. state-weighted land-area expectation."""
    labels = [BWS_CATEGORIES[int(c)] for c in dist["bws_cat"]]
    y = np.arange(len(dist))
    h = 0.36

    fig, ax = plt.subplots(figsize=(8, 4.6))
    ax.barh(y - h / 2 - 0.01, dist["observed_share"], height=h, color=OBSERVED_COLOR, label="Data centers (observed)")
    ax.barh(y + h / 2 + 0.01, dist["expected_share"], height=h, color=EXPECTED_COLOR,
            label="Random sites in same states (expected)")
    for yi, v in zip(y, dist["observed_share"]):
        ax.text(v + 0.005, yi - h / 2, f"{v:.0%}", va="center", fontsize=8, color=INK_PRIMARY)
    ax.set_yticks(y, labels)
    ax.invert_yaxis()
    ax.xaxis.set_major_formatter(matplotlib.ticker.PercentFormatter(1.0))
    ax.grid(axis="x", color=GRID_COLOR, linewidth=0.8)
    ax.set_xlabel("Share")
    ax.legend(frameon=False, fontsize=8.5, loc="lower left", bbox_to_anchor=(0, 1.0), ncol=2,
              labelcolor=INK_SECONDARY)
    ax.set_title("Where data centers sit vs. where land is", loc="left", fontsize=12, pad=28)
    _style(ax)
    return _save(fig, out)


def plot_null_distribution(res: NullModelResult, out: Path, title_suffix: str = "") -> Path:
    fig, ax = plt.subplots(figsize=(8, 4.2))
    ax.hist(res.null_draws, bins=60, color="#84b9f3", edgecolor="white", linewidth=0.5)
    ax.axvline(res.observed_share, color=INK_PRIMARY, linewidth=2)
    ax.text(res.observed_share, ax.get_ylim()[1] * 0.92, f"  observed {res.observed_share:.1%}",
            color=INK_PRIMARY, fontsize=9, va="top")
    ax.text(res.expected_share, ax.get_ylim()[1] * 0.98, f"null mean {res.expected_share:.1%}",
            color=INK_SECONDARY, fontsize=8.5, ha="center", va="top")
    ax.xaxis.set_major_formatter(matplotlib.ticker.PercentFormatter(1.0))
    ax.set_xlabel("Share of data centers in stressed basins")
    ax.set_ylabel("Simulations")
    ax.grid(axis="y", color=GRID_COLOR, linewidth=0.8)
    ax.set_title(f"State-stratified null model{title_suffix} ({_fmt_p(res.p_value)})", loc="left", fontsize=12)
    _style(ax)
    return _save(fig, out)


def _fmt_p(p: float) -> str:
    return "p < 0.001" if p < 0.001 else f"p = {p:.3f}"


def plot_future_exposure(table: pd.DataFrame, out: Path) -> Path:
    fig, ax = plt.subplots(figsize=(8, 4.4))
    ends = []
    for scen, label in SCENARIOS.items():
        t = table[table["scenario"] == scen].sort_values("year")
        if t.empty:
            continue
        ax.plot(t["year"], t["share_stressed"], color=SCENARIO_COLORS[scen], linewidth=2,
                marker="o", markersize=8, markeredgecolor="white", markeredgewidth=1.5, label=label)
        last = t.iloc[-1]
        ends.append([float(last["share_stressed"]), scen, float(last["year"])])

    # Direct end labels, nudged apart so equal values do not overprint.
    ends.sort()
    min_gap = 0.045
    for i in range(1, len(ends)):
        ends[i][0] = max(ends[i][0], ends[i - 1][0] + min_gap)
    for y_label, scen, x in ends:
        value = table[(table["scenario"] == scen) & (table["year"] == x)]["share_stressed"].iloc[0]
        ax.annotate(f"{scen.upper()} {value:.0%}", (x, y_label), xytext=(10, 0), textcoords="offset points",
                    va="center", fontsize=8.5, color=INK_PRIMARY, annotation_clip=False)

    years = sorted(table["year"].unique())
    ax.set_xticks(years, ["Baseline" if y == years[0] else str(y) for y in years])
    ax.set_xlim(years[0] - 3, years[-1] + 14)
    ax.set_ylim(0, 1.05)
    ax.yaxis.set_major_formatter(matplotlib.ticker.PercentFormatter(1.0))
    ax.set_ylabel("Data centers in stressed basins")
    ax.grid(axis="y", color=GRID_COLOR, linewidth=0.8)
    ax.legend(frameon=False, fontsize=8.5, loc="lower left", bbox_to_anchor=(0, 1.0), ncol=3,
              labelcolor=INK_SECONDARY, handlelength=1.5, columnspacing=1.2)
    ax.set_title("Projected water stress around today's data centers (CMIP6)", loc="left", fontsize=12, pad=26)
    _style(ax)
    return _save(fig, out)


def plot_group_comparison(df: pd.DataFrame, group_col: str, out: Path,
                          stress_col: str = "is_stressed", n_boot: int = 3_000, seed: int = 0,
                          comparison: GroupComparison | None = None) -> Path:
    """Stressed share per operator group with bootstrap 95% intervals (dot + interval)."""
    d = df.dropna(subset=[stress_col])
    rng = np.random.default_rng(seed)
    rows = []
    for name, grp in d.groupby(group_col):
        x = grp[stress_col].to_numpy(dtype=float)
        if len(x) < 5:
            continue
        boots = rng.choice(x, size=(n_boot, len(x))).mean(axis=1)
        rows.append((name, len(x), x.mean(), *np.quantile(boots, [0.025, 0.975])))
    t = pd.DataFrame(rows, columns=["group", "n", "share", "lo", "hi"]).sort_values("share")

    fig, ax = plt.subplots(figsize=(8, 0.55 * len(t) + 1.6))
    y = np.arange(len(t))
    ax.hlines(y, t["lo"], t["hi"], color="#84b9f3", linewidth=2)
    ax.plot(t["share"], y, "o", color=OBSERVED_COLOR, markersize=8, markeredgecolor="white", markeredgewidth=1.5)
    ax.set_yticks(y, [f"{g}  (n={n})" for g, n in zip(t["group"], t["n"])])
    ax.xaxis.set_major_formatter(matplotlib.ticker.PercentFormatter(1.0))
    ax.set_xlabel("Share in stressed basins (95% bootstrap CI)")
    ax.grid(axis="x", color=GRID_COLOR, linewidth=0.8)
    title = "Operator groups"
    if comparison is not None:
        title += f" — hyperscalers vs others: {comparison.diff:+.1%}, {_fmt_p(comparison.p_value)}"
    ax.set_title(title, loc="left", fontsize=12)
    _style(ax)
    return _save(fig, out)
