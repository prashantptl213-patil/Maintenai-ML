"""
Step 1 - Data collection.

WHY
    Every downstream number depends on reading the right file in the right
    shape. Failing loudly here (missing columns, wrong types) is far cheaper
    than debugging a strange model later.

HOW
    * Read the CSV with a BOM-tolerant encoding (the UCI file ships with one).
    * Check that every expected column is present.
    * Record provenance - file size and SHA-256 - so a report can always be
      traced back to the exact bytes it was produced from.
    * Build a data dictionary describing the role of every column.
"""

from __future__ import annotations

import hashlib
from pathlib import Path

import pandas as pd

from src.config import DATASET_SOURCE, FAILURE_MODES, ID_COLUMNS, RAW_TO_CLEAN

# Role of every raw column - drives the data dictionary in the report.
_COLUMN_ROLES = {
    "UDI": ("identifier", "Row number. Carries no physical meaning - dropped."),
    "Product ID": ("identifier", "Serial number; its first letter repeats `Type` - dropped."),
    "Type": ("feature", "Product quality variant: L, M or H."),
    "Air temperature [K]": ("feature", "Ambient temperature, random walk around 300 K."),
    "Process temperature [K]": ("feature", "Machine temperature, air temperature + ~10 K."),
    "Rotational speed [rpm]": ("feature", "Spindle speed derived from a 2860 W power target."),
    "Torque [Nm]": ("feature", "Normally distributed around 40 Nm."),
    "Tool wear [min]": ("feature", "Minutes of use on the current tool."),
    "Machine failure": ("target", "1 if the machine failed for any reason."),
}
for _code in FAILURE_MODES:
    _COLUMN_ROLES[_code.upper()] = (
        "leakage",
        f"{FAILURE_MODES[_code]} flag - only known after the failure, never a model input.",
    )


def file_fingerprint(path: Path) -> str:
    """Return the SHA-256 of a file, read in chunks so large files are fine."""
    digest = hashlib.sha256()
    with open(path, "rb") as handle:
        for chunk in iter(lambda: handle.read(1 << 20), b""):
            digest.update(chunk)
    return digest.hexdigest()


def load_raw_data(path: Path) -> pd.DataFrame:
    """Load the raw AI4I CSV and verify that it has the expected columns."""
    path = Path(path)
    if not path.exists():
        raise FileNotFoundError(
            f"Dataset not found at {path}.\n"
            f"Download it from {DATASET_SOURCE['url']} and save it as data/raw/ai4i2020.csv"
        )

    df = pd.read_csv(path, encoding="utf-8-sig")
    df.columns = [column.strip() for column in df.columns]

    missing = [column for column in RAW_TO_CLEAN if column not in df.columns]
    if missing:
        raise ValueError(f"Dataset is missing required columns: {missing}")

    return df


def describe_raw_data(df: pd.DataFrame, path: Path) -> dict:
    """Summarise what was collected: size, provenance and a data dictionary."""
    path = Path(path)

    dictionary = []
    for column in df.columns:
        role, description = _COLUMN_ROLES.get(column, ("unused", "Not part of the documented schema."))
        dictionary.append(
            {
                "column": column,
                "dtype": str(df[column].dtype),
                "role": role,
                "unique_values": int(df[column].nunique()),
                "missing": int(df[column].isna().sum()),
                "description": description,
            }
        )

    return {
        "step": 1,
        "title": "Data collection",
        "why": (
            "Validate the source before anything else: a wrong file, a missing column or a "
            "changed schema would silently corrupt every later step."
        ),
        "how": [
            "Read the CSV with a BOM-tolerant UTF-8 decoder.",
            "Assert that all 12 required columns are present.",
            "Fingerprint the file (SHA-256) so results are traceable to the exact bytes.",
            "Classify each column as identifier, feature, target or leakage.",
        ],
        "source": DATASET_SOURCE,
        "file": {
            "name": path.name,
            "size_kb": round(path.stat().st_size / 1024, 1),
            "sha256": file_fingerprint(path),
        },
        "rows": int(len(df)),
        "columns": int(df.shape[1]),
        "identifier_columns": [c for c in ID_COLUMNS if c in df.columns],
        "data_dictionary": dictionary,
        "findings": [
            f"{len(df):,} rows x {df.shape[1]} columns loaded.",
            "6 usable sensor/process features, 1 binary target and 5 failure-mode flags.",
            "Failure-mode flags (TWF, HDF, PWF, OSF, RNF) are outcomes, not inputs - "
            "they are excluded from modelling to avoid target leakage.",
        ],
    }
