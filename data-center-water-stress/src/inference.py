"""Statistical tests: are data centers over-represented in water-stressed basins?"""
from __future__ import annotations

from dataclasses import dataclass, field

import numpy as np
import pandas as pd

from .config import BWS_ORDER


def _norm(s: pd.Series) -> pd.Series:
    return s.astype(str).str.strip().str.lower()


def add_stress_flag(df: pd.DataFrame, stressed_cats: frozenset[int], col: str = "is_stressed") -> pd.DataFrame:
    out = df.copy()
    out[col] = out["bws_cat"].isin(stressed_cats).where(out["bws_cat"].notna())
    return out


# --------------------------------------------------------------------------
# 1. State-stratified null model
# --------------------------------------------------------------------------
@dataclass
class NullModelResult:
    n_datacenters: int
    n_states: int
    observed_share: float
    expected_share: float
    null_ci_low: float
    null_ci_high: float
    p_value: float               # one-sided: observed >= null
    null_draws: np.ndarray = field(repr=False)
    by_state: pd.DataFrame = field(repr=False)
    unmatched_states: list[str] = field(default_factory=list)

    @property
    def ratio(self) -> float:
        return self.observed_share / self.expected_share if self.expected_share > 0 else np.nan


def _state_area_shares(baseline: pd.DataFrame, stressed_cats: frozenset[int]) -> pd.DataFrame:
    """Share of each state's land area (with known bws) that lies in stressed basins."""
    b = baseline.dropna(subset=["bws_cat", "area_km2"]).copy()
    b["state_key"] = _norm(b["name_1"])
    b["stressed_area"] = b["area_km2"].where(b["bws_cat"].isin(stressed_cats), 0.0)
    agg = b.groupby("state_key").agg(area_km2=("area_km2", "sum"), stressed_area_km2=("stressed_area", "sum"))
    agg["p_stressed_area"] = agg["stressed_area_km2"] / agg["area_km2"]
    return agg


def state_stratified_null(datacenters: pd.DataFrame, baseline: pd.DataFrame,
                          stressed_cats: frozenset[int], n_iter: int = 20_000,
                          seed: int = 42, state_col: str = "state") -> NullModelResult:
    """Compare the observed stressed share with 'random sites inside the same states'.

    Under the null, each data center in state s lands in a stressed basin with probability
    p_s = stressed land area / total land area of s. Independent draws make the stressed count
    in s ~ Binomial(n_s, p_s), so the national null is a sum of binomials - exact and fast.
    This controls for which states data centers are in, but NOT for where people and cities
    are inside a state (see README limitations).
    """
    dc = datacenters.dropna(subset=["bws_cat"]).copy()
    dc["state_key"] = _norm(dc[state_col])
    shares = _state_area_shares(baseline, stressed_cats)

    unmatched = sorted(set(dc["state_key"]) - set(shares.index))
    dc = dc[dc["state_key"].isin(shares.index)]
    if dc.empty:
        raise ValueError("No data centers could be matched to Aqueduct states (name_1).")

    dc["is_stressed"] = dc["bws_cat"].isin(stressed_cats)
    by_state = dc.groupby("state_key").agg(n=("is_stressed", "size"), n_stressed=("is_stressed", "sum"))
    by_state = by_state.join(shares[["p_stressed_area"]])
    by_state["observed_share"] = by_state["n_stressed"] / by_state["n"]
    by_state["expected_stressed"] = by_state["n"] * by_state["p_stressed_area"]

    rng = np.random.default_rng(seed)
    n_total = int(by_state["n"].sum())
    draws = np.zeros(n_iter)
    for n_s, p_s in zip(by_state["n"].to_numpy(), by_state["p_stressed_area"].to_numpy()):
        draws += rng.binomial(int(n_s), float(p_s), size=n_iter)
    null_shares = draws / n_total

    observed = float(by_state["n_stressed"].sum() / n_total)
    p_value = (np.sum(null_shares >= observed) + 1) / (n_iter + 1)

    return NullModelResult(
        n_datacenters=n_total,
        n_states=len(by_state),
        observed_share=observed,
        expected_share=float(by_state["expected_stressed"].sum() / n_total),
        null_ci_low=float(np.quantile(null_shares, 0.025)),
        null_ci_high=float(np.quantile(null_shares, 0.975)),
        p_value=float(p_value),
        null_draws=null_shares,
        by_state=by_state.sort_values("n", ascending=False).reset_index(),
        unmatched_states=unmatched,
    )


def category_distribution(datacenters: pd.DataFrame, baseline: pd.DataFrame,
                          state_col: str = "state") -> pd.DataFrame:
    """Observed share of data centers per bws category vs. the state-weighted land-area expectation."""
    dc = datacenters.dropna(subset=["bws_cat"]).copy()
    dc["state_key"] = _norm(dc[state_col])

    b = baseline.dropna(subset=["bws_cat", "area_km2"]).copy()
    b["state_key"] = _norm(b["name_1"])
    area = b.pivot_table(index="state_key", columns="bws_cat", values="area_km2", aggfunc="sum", fill_value=0)
    area = area.div(area.sum(axis=1), axis=0)

    dc = dc[dc["state_key"].isin(area.index)]
    weights = dc["state_key"].value_counts()
    expected = area.loc[weights.index].mul(weights, axis=0).sum() / weights.sum()
    observed = dc["bws_cat"].value_counts(normalize=True)

    cats = [c for c in BWS_ORDER if c in set(expected.index) | set(observed.index)]
    return pd.DataFrame({
        "bws_cat": cats,
        "observed_share": [float(observed.get(c, 0.0)) for c in cats],
        "expected_share": [float(expected.get(c, 0.0)) for c in cats],
        "n_datacenters": [int((dc["bws_cat"] == c).sum()) for c in cats],
    })


# --------------------------------------------------------------------------
# 2. Group comparison (e.g. hyperscalers vs. others)
# --------------------------------------------------------------------------
@dataclass
class GroupComparison:
    group_a: str
    group_b: str
    n_a: int
    n_b: int
    share_a: float
    share_b: float
    diff: float
    ci_low: float
    ci_high: float
    p_value: float  # two-sided permutation test


def compare_stressed_share(df: pd.DataFrame, group_col: str, group_a, group_b,
                           stress_col: str = "is_stressed", n_boot: int = 5_000,
                           n_perm: int = 5_000, seed: int = 42) -> GroupComparison:
    """Difference in stressed share (A - B): bootstrap 95% CI + two-sided permutation p-value."""
    d = df.dropna(subset=[stress_col])
    a = d.loc[d[group_col] == group_a, stress_col].to_numpy(dtype=float)
    b = d.loc[d[group_col] == group_b, stress_col].to_numpy(dtype=float)
    if len(a) == 0 or len(b) == 0:
        raise ValueError(f"Empty group: {group_a} n={len(a)}, {group_b} n={len(b)}")

    rng = np.random.default_rng(seed)
    observed = a.mean() - b.mean()

    boot = (rng.choice(a, size=(n_boot, len(a))).mean(axis=1)
            - rng.choice(b, size=(n_boot, len(b))).mean(axis=1))

    pooled = np.concatenate([a, b])
    perm = np.empty(n_perm)
    for i in range(n_perm):
        rng.shuffle(pooled)
        perm[i] = pooled[: len(a)].mean() - pooled[len(a):].mean()
    p_value = (np.sum(np.abs(perm) >= abs(observed)) + 1) / (n_perm + 1)

    return GroupComparison(
        group_a=str(group_a), group_b=str(group_b), n_a=len(a), n_b=len(b),
        share_a=float(a.mean()), share_b=float(b.mean()), diff=float(observed),
        ci_low=float(np.quantile(boot, 0.025)), ci_high=float(np.quantile(boot, 0.975)),
        p_value=float(p_value),
    )
