"""
Central configuration.

Everything that might reasonably be tweaked - file locations, column names,
split ratios, business costs - lives here so the rest of the code never has
magic numbers sprinkled through it.
"""

from __future__ import annotations

import os
from dataclasses import dataclass, field
from pathlib import Path

# --------------------------------------------------------------------------- #
# Paths
# --------------------------------------------------------------------------- #

PROJECT_ROOT = Path(__file__).resolve().parent.parent

RAW_DATA_PATH = PROJECT_ROOT / "data" / "raw" / "ai4i2020.csv"
PROCESSED_DATA_PATH = PROJECT_ROOT / "data" / "processed" / "ai4i2020_clean.csv"
ARTIFACTS_DIR = PROJECT_ROOT / "artifacts"
REPORTS_DIR = PROJECT_ROOT / "reports"

DATASET_SOURCE = {
    "name": "AI4I 2020 Predictive Maintenance Dataset",
    "publisher": "UCI Machine Learning Repository (S. Matzka, 2020)",
    "url": "https://archive.ics.uci.edu/dataset/601/ai4i+2020+predictive+maintenance+dataset",
    "licence": "CC BY 4.0",
    "nature": "Synthetic - generated to mirror real milling-machine telemetry",
}

# --------------------------------------------------------------------------- #
# Columns
#
# The raw CSV uses long, unit-suffixed headers. Cleaning renames them to the
# short snake_case names below, and every later step uses the short names.
# --------------------------------------------------------------------------- #

RAW_TO_CLEAN = {
    "Type": "type",
    "Air temperature [K]": "air_temp_k",
    "Process temperature [K]": "process_temp_k",
    "Rotational speed [rpm]": "rotational_speed_rpm",
    "Torque [Nm]": "torque_nm",
    "Tool wear [min]": "tool_wear_min",
    "Machine failure": "machine_failure",
    "TWF": "twf",
    "HDF": "hdf",
    "PWF": "pwf",
    "OSF": "osf",
    "RNF": "rnf",
}

ID_COLUMNS = ["UDI", "Product ID"]

CATEGORICAL_FEATURES = ["type"]
NUMERIC_FEATURES = [
    "air_temp_k",
    "process_temp_k",
    "rotational_speed_rpm",
    "torque_nm",
    "tool_wear_min",
]
RAW_FEATURES = CATEGORICAL_FEATURES + NUMERIC_FEATURES

ENGINEERED_FEATURES = ["temp_gap_k", "power_w", "strain_nm_min"]

TARGET = "machine_failure"

# Failure-mode flags. They describe *why* a machine failed, so they are only
# known after the fact and must never be used as model inputs (target leakage).
FAILURE_MODES = {
    "twf": "Tool wear failure",
    "hdf": "Heat dissipation failure",
    "pwf": "Power failure",
    "osf": "Overstrain failure",
    "rnf": "Random failure",
}

PRODUCT_TYPES = {"L": "Low quality (50%)", "M": "Medium quality (30%)", "H": "High quality (20%)"}

# Human friendly labels used by reports and the dashboard.
FEATURE_LABELS = {
    "type": "Product type",
    "air_temp_k": "Air temperature (K)",
    "process_temp_k": "Process temperature (K)",
    "rotational_speed_rpm": "Rotational speed (rpm)",
    "torque_nm": "Torque (Nm)",
    "tool_wear_min": "Tool wear (min)",
    "temp_gap_k": "Temperature gap (K)",
    "power_w": "Mechanical power (W)",
    "strain_nm_min": "Strain - torque x wear (Nm.min)",
}


# --------------------------------------------------------------------------- #
# Training settings
# --------------------------------------------------------------------------- #


@dataclass
class TrainingConfig:
    """Knobs for one pipeline run. Defaults reproduce the published results."""

    data_path: Path = RAW_DATA_PATH
    processed_path: Path = PROCESSED_DATA_PATH
    artifacts_dir: Path = ARTIFACTS_DIR
    reports_dir: Path = REPORTS_DIR

    random_state: int = 42

    # 60 / 20 / 20 stratified split:
    #   train      -> tuning, cross-validation and calibration
    #   validation -> choosing the alert threshold (never used for fitting)
    #   test       -> touched exactly once, for the final honest numbers
    validation_size: float = 0.20
    test_size: float = 0.20
    cv_folds: int = 5

    # Illustrative business costs. A missed failure means unplanned downtime,
    # scrap and possibly a safety incident; a false alarm costs one inspection.
    cost_false_negative: float = 50_000.0
    cost_false_positive: float = 2_000.0

    # `fast` shrinks the hyper-parameter grids - handy for CI and smoke tests.
    fast: bool = False

    n_jobs: int = field(default_factory=lambda: int(os.getenv("N_JOBS", "-1")))
