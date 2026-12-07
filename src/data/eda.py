"""
Step 3 - Exploratory data analysis (EDA).

WHY
    Before choosing features or models we need to know what the data looks
    like: how rare failures are, which sensors separate failures from normal
    operation, and how sensors relate to each other. EDA findings directly
    motivate the decisions in steps 4 and 5.

HOW
    * Class balance and failure rate per product type.
    * Per-feature statistics split by outcome, plus an effect size
      (standardised mean difference) so features can be ranked.
    * Class-conditional histograms and decile "risk curves".
    * Pearson correlation matrix.

Everything is returned as plain numbers so the dashboard can draw it without
needing access to the raw data.
"""

from __future__ import annotations

import numpy as np
import pandas as pd

from src.config import FAILURE_MODES, FEATURE_LABELS, NUMERIC_FEATURES, PRODUCT_TYPES, TARGET


def _histogram_by_class(df: pd.DataFrame, column: str, bins: int = 30) -> dict:
    """Density histograms for normal vs failure rows on shared bin edges."""
    edges = np.histogram_bin_edges(df[column], bins=bins)
    normal, _ = np.histogram(df.loc[df[TARGET] == 0, column], bins=edges, density=True)
    failure, _ = np.histogram(df.loc[df[TARGET] == 1, column], bins=edges, density=True)
    centres = (edges[:-1] + edges[1:]) / 2
    return {
        "bin_centres": centres.round(3).tolist(),
        "bin_width": float(edges[1] - edges[0]),
        "normal_density": normal.round(6).tolist(),
        "failure_density": failure.round(6).tolist(),
    }


def _risk_curve(df: pd.DataFrame, column: str, buckets: int = 10) -> dict:
    """Failure rate per quantile bucket - shows *where* along a sensor risk rises."""
    binned = pd.qcut(df[column], q=buckets, duplicates="drop")
    grouped = df.groupby(binned, observed=True)[TARGET].agg(["mean", "size"])
    return {
        "bucket_mid": [round(float(interval.mid), 2) for interval in grouped.index],
        "failure_rate": grouped["mean"].round(4).tolist(),
        "rows": grouped["size"].astype(int).tolist(),
    }


def explore(df: pd.DataFrame, numeric_columns: list[str] | None = None) -> dict:
    """Compute every EDA summary used by the report and the dashboard."""
    numeric_columns = numeric_columns or NUMERIC_FEATURES
    failures = int(df[TARGET].sum())
    total = int(len(df))
    failure_rate = failures / total

    # Failure rate per product type.
    by_type = (
        df.groupby("type")[TARGET]
        .agg(["mean", "sum", "size"])
        .reindex(list(PRODUCT_TYPES))
        .rename(columns={"mean": "failure_rate", "sum": "failures", "size": "rows"})
    )
    by_type_records = [
        {"type": t, "label": PRODUCT_TYPES[t], **{k: float(v) for k, v in row.items()}}
        for t, row in by_type.iterrows()
    ]

    # Per-feature separation. Cohen's d style effect size with pooled std.
    feature_stats = []
    for column in numeric_columns:
        normal = df.loc[df[TARGET] == 0, column]
        failure = df.loc[df[TARGET] == 1, column]
        pooled_std = np.sqrt((normal.var() + failure.var()) / 2) or 1.0
        feature_stats.append(
            {
                "feature": column,
                "label": FEATURE_LABELS.get(column, column),
                "mean_normal": float(normal.mean()),
                "mean_failure": float(failure.mean()),
                "median_normal": float(normal.median()),
                "median_failure": float(failure.median()),
                "std": float(df[column].std()),
                "min": float(df[column].min()),
                "max": float(df[column].max()),
                "effect_size": float((failure.mean() - normal.mean()) / pooled_std),
            }
        )
    feature_stats.sort(key=lambda s: abs(s["effect_size"]), reverse=True)

    correlation = df[numeric_columns + [TARGET]].corr().round(3)

    report = {
        "step": 3,
        "title": "Exploratory data analysis",
        "why": (
            "Understand the problem before modelling it: how imbalanced the target is, which "
            "sensors separate failures from normal operation, and which relationships are "
            "non-linear. These findings justify the feature and model choices that follow."
        ),
        "how": [
            "Measure class balance and failure rate per product type.",
            "Compare each sensor's distribution for failed vs healthy machines (effect size).",
            "Plot failure rate across sensor deciles to reveal non-linear risk zones.",
            "Inspect the correlation matrix for redundancy.",
        ],
        "class_balance": {"normal": total - failures, "failure": failures, "failure_rate": failure_rate},
        "failure_rate_by_type": by_type_records,
        "failure_modes": {code: int(df[code].sum()) for code in FAILURE_MODES if code in df},
        "feature_stats": feature_stats,
        "histograms": {c: _histogram_by_class(df, c) for c in numeric_columns},
        "risk_curves": {c: _risk_curve(df, c) for c in numeric_columns},
        "correlation": {"columns": correlation.columns.tolist(), "matrix": correlation.values.tolist()},
    }
    report["findings"] = _eda_findings(report, correlation)
    return report


def _eda_findings(report: dict, correlation: pd.DataFrame) -> list[str]:
    balance = report["class_balance"]
    strongest = report["feature_stats"][0]
    types = {r["type"]: r["failure_rate"] for r in report["failure_rate_by_type"]}
    torque_curve = report["risk_curves"]["torque_nm"]["failure_rate"]
    speed_curve = report["risk_curves"]["rotational_speed_rpm"]["failure_rate"]
    temp_corr = correlation.loc["air_temp_k", "process_temp_k"]
    speed_torque_corr = correlation.loc["rotational_speed_rpm", "torque_nm"]

    return [
        f"Severe imbalance: only {balance['failure_rate']:.1%} of records are failures "
        f"({balance['failure']} of {balance['normal'] + balance['failure']:,}). Accuracy is "
        "therefore meaningless - a model that never predicts failure scores ~97%. "
        "We optimise PR-AUC and recall instead.",
        f"Strongest single separator is {strongest['label']} (effect size "
        f"{strongest['effect_size']:+.2f}).",
        f"Risk is U-shaped, not linear: failure rate is {torque_curve[0]:.1%} in the lowest "
        f"torque decile, {min(torque_curve):.1%} mid-range and {torque_curve[-1]:.1%} in the "
        f"highest; for speed it is {speed_curve[0]:.1%} at the low end. Linear models will "
        "struggle unless we engineer features - tree ensembles should not.",
        f"Low-quality (L) products fail at {types['L']:.1%} vs {types['H']:.1%} for H - "
        "product type stays in as a feature.",
        f"Air and process temperature are highly correlated (r = {temp_corr:.2f}); speed and "
        f"torque are strongly anti-correlated (r = {speed_torque_corr:.2f}). Their "
        "*combinations* (gap, power) carry the physics - motivating step 4.",
    ]
