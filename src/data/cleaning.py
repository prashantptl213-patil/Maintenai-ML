"""
Step 2 - Cleaning and data-quality audit.

WHY
    Models learn whatever is in the data, including mistakes. Cleaning makes
    the input trustworthy; the audit makes every decision visible so nobody
    has to guess what was changed.

HOW
    1. Drop identifier columns - they carry no physics and invite overfitting.
    2. Rename columns to short snake_case names.
    3. Coerce types and normalise the categorical `type` column.
    4. Handle missing values (drop rows without a label, median-impute features).
    5. Remove physically impossible readings (e.g. negative Kelvin).
    6. Remove exact duplicate records.
    7. *Flag* statistical outliers with the IQR rule - but keep them, because
       extreme readings are exactly where failures live.
    8. Audit label consistency between `machine_failure` and the mode flags.

The same validation rules are reused at inference time by `validate_features`
so the API rejects anything the model was never trained to handle.
"""

from __future__ import annotations

import numpy as np
import pandas as pd

from src.config import (
    FAILURE_MODES,
    ID_COLUMNS,
    NUMERIC_FEATURES,
    PRODUCT_TYPES,
    RAW_FEATURES,
    RAW_TO_CLEAN,
    TARGET,
)

LABEL_COLUMNS = [TARGET, *FAILURE_MODES]


# --------------------------------------------------------------------------- #
# Validation shared by training and inference
# --------------------------------------------------------------------------- #


def validate_features(df: pd.DataFrame) -> pd.DataFrame:
    """
    Check one or more readings and return a clean copy of the feature columns.

    Raises ValueError with a readable message on the first problem found.
    """
    missing = [column for column in RAW_FEATURES if column not in df.columns]
    if missing:
        raise ValueError(f"Missing feature columns: {missing}")

    x = df[RAW_FEATURES].copy()
    x["type"] = x["type"].astype(str).str.strip().str.upper()

    bad_types = sorted(set(x["type"]) - set(PRODUCT_TYPES))
    if bad_types:
        raise ValueError(f"Product type must be one of L, M or H (got {bad_types})")

    for column in NUMERIC_FEATURES:
        x[column] = pd.to_numeric(x[column], errors="raise").astype(float)
        if not np.isfinite(x[column]).all():
            raise ValueError(f"{column} contains NaN or infinite values")
        if (x[column] < 0).any():
            raise ValueError(f"{column} cannot be negative")

    if (x[["air_temp_k", "process_temp_k"]] <= 0).any().any():
        raise ValueError("Temperatures are in Kelvin and must be greater than zero")

    return x


# --------------------------------------------------------------------------- #
# Training-time cleaning
# --------------------------------------------------------------------------- #


def _iqr_outliers(series: pd.Series) -> pd.Series:
    """Boolean mask of values outside the classic 1.5 x IQR fences."""
    q1, q3 = series.quantile([0.25, 0.75])
    spread = q3 - q1
    return (series < q1 - 1.5 * spread) | (series > q3 + 1.5 * spread)


def clean_data(raw: pd.DataFrame) -> tuple[pd.DataFrame, dict]:
    """Run the full cleaning recipe and return (clean frame, audit report)."""
    actions: list[dict] = []
    rows_in = len(raw)

    def log(action: str, rows_affected: int, decision: str) -> None:
        actions.append({"action": action, "rows_affected": int(rows_affected), "decision": decision})

    # 1. Identifiers out -------------------------------------------------------
    df = raw.drop(columns=[c for c in ID_COLUMNS if c in raw.columns])
    log(
        "Drop identifier columns (UDI, Product ID)",
        0,
        "Row numbers and serials have no causal link to failure; keeping them lets a model "
        "memorise rows instead of learning physics.",
    )

    # 2. Friendly names --------------------------------------------------------
    df = df.rename(columns=RAW_TO_CLEAN)[list(RAW_TO_CLEAN.values())]

    # 3. Types -----------------------------------------------------------------
    df["type"] = df["type"].astype(str).str.strip().str.upper()
    unparseable = 0
    for column in NUMERIC_FEATURES + LABEL_COLUMNS:
        before = df[column].isna().sum()
        df[column] = pd.to_numeric(df[column], errors="coerce")
        unparseable += df[column].isna().sum() - before
    log(
        "Coerce numeric columns",
        unparseable,
        "Text that cannot be parsed as a number becomes missing and is handled below.",
    )

    # 4. Missing values --------------------------------------------------------
    no_label = df[TARGET].isna()
    df = df.loc[~no_label].copy()
    log(
        "Drop rows without a target label",
        no_label.sum(),
        "A row with no outcome cannot teach a supervised model anything.",
    )

    imputed = 0
    for column in NUMERIC_FEATURES:
        gaps = df[column].isna()
        if gaps.any():
            df.loc[gaps, column] = df[column].median()
            imputed += gaps.sum()
    df[list(FAILURE_MODES)] = df[list(FAILURE_MODES)].fillna(0)
    log(
        "Median-impute missing sensor values",
        imputed,
        "Median is robust to the skewed tails of rpm and torque. (AI4I has no gaps - this "
        "guards against future files.)",
    )

    # 5. Physically impossible readings ----------------------------------------
    invalid = (
        ~df["type"].isin(PRODUCT_TYPES)
        | (df[["air_temp_k", "process_temp_k"]] <= 0).any(axis=1)
        | (df[["rotational_speed_rpm", "torque_nm", "tool_wear_min"]] < 0).any(axis=1)
        | ~df[TARGET].isin([0, 1])
    )
    df = df.loc[~invalid].copy()
    log(
        "Remove physically impossible rows",
        invalid.sum(),
        "Unknown product types, Kelvin <= 0, negative speed/torque/wear or a non-binary "
        "label indicate a sensor or logging fault.",
    )

    # 6. Duplicates ------------------------------------------------------------
    duplicated = df.duplicated(subset=RAW_FEATURES + LABEL_COLUMNS)
    df = df.loc[~duplicated].copy()
    log(
        "Remove exact duplicate records",
        duplicated.sum(),
        "Duplicates over-weight some readings and can leak between train and test.",
    )

    for column in LABEL_COLUMNS:
        df[column] = df[column].astype(int)
    df = df.reset_index(drop=True)

    # 7. Outlier audit (flag, don't drop) --------------------------------------
    overall_rate = float(df[TARGET].mean())
    outliers = []
    for column in NUMERIC_FEATURES:
        mask = _iqr_outliers(df[column])
        outliers.append(
            {
                "feature": column,
                "outliers": int(mask.sum()),
                "share": float(mask.mean()),
                "failure_rate_in_outliers": float(df.loc[mask, TARGET].mean()) if mask.any() else 0.0,
                "failure_rate_overall": overall_rate,
            }
        )
    log(
        "Flag IQR outliers (kept)",
        sum(o["outliers"] for o in outliers),
        "Extreme torque and speed are the failure signal itself; removing them would delete "
        "the very cases the model must catch. See the outlier table.",
    )

    # 8. Label consistency -----------------------------------------------------
    any_mode = df[list(FAILURE_MODES)].sum(axis=1) > 0
    failure_without_mode = int(((df[TARGET] == 1) & ~any_mode).sum())
    mode_without_failure = int(((df[TARGET] == 0) & any_mode).sum())
    log(
        "Audit label consistency (kept as recorded)",
        failure_without_mode + mode_without_failure,
        "The official `Machine failure` label is used unchanged. Mismatches are documented "
        "label noise in AI4I (mostly random failures) and are too few to justify relabelling.",
    )

    report = {
        "step": 2,
        "title": "Cleaning & data quality",
        "why": (
            "A model is only as trustworthy as its inputs. Every cleaning decision is logged "
            "so the transformation from raw file to training table is fully auditable."
        ),
        "how": [a["action"] for a in actions],
        "rows_in": int(rows_in),
        "rows_out": int(len(df)),
        "rows_removed": int(rows_in - len(df)),
        "actions": actions,
        "outliers": outliers,
        "label_audit": {
            "failure_without_mode": failure_without_mode,
            "mode_without_failure": mode_without_failure,
            "mode_counts": {code: int(df[code].sum()) for code in FAILURE_MODES},
        },
        "findings": _cleaning_findings(rows_in, df, outliers, failure_without_mode, mode_without_failure),
    }
    return df, report


def _cleaning_findings(rows_in, df, outliers, failure_without_mode, mode_without_failure) -> list[str]:
    """Turn the audit numbers into plain-English bullet points."""
    removed = rows_in - len(df)
    torque = next(o for o in outliers if o["feature"] == "torque_nm")
    speed = next(o for o in outliers if o["feature"] == "rotational_speed_rpm")
    return [
        f"{removed} of {rows_in:,} rows removed - the dataset arrives clean (no gaps, no duplicates)."
        if removed == 0
        else f"{removed} of {rows_in:,} rows removed by the quality rules.",
        f"Torque outliers fail at {torque['failure_rate_in_outliers']:.0%} versus "
        f"{torque['failure_rate_overall']:.1%} overall - outliers are signal, so they are kept.",
        f"Speed outliers ({speed['outliers']} rows) fail at {speed['failure_rate_in_outliers']:.0%}.",
        f"Label noise: {failure_without_mode} failures have no mode flag and "
        f"{mode_without_failure} mode flags have no failure - documented, not altered.",
    ]
