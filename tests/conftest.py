"""
Shared fixtures.

The real AI4I file is not committed, so tests build a small synthetic stand-in
that follows the same documented failure rules (heat dissipation, power,
overstrain). That keeps the suite fast, self-contained and runnable in CI.
"""

from __future__ import annotations

import numpy as np
import pandas as pd
import pytest

from src.config import TrainingConfig


def make_ai4i_like(rows: int = 1500, seed: int = 0) -> pd.DataFrame:
    rng = np.random.default_rng(seed)
    product = rng.choice(["L", "M", "H"], rows, p=[0.5, 0.3, 0.2])
    air = rng.normal(300, 2, rows)
    process = air + rng.normal(10, 1, rows)
    rpm = rng.normal(1540, 180, rows).clip(1170, 2880)
    torque = rng.normal(40, 10, rows).clip(3, 77)
    wear = rng.integers(0, 250, rows)

    power = torque * rpm * 2 * np.pi / 60
    hdf = ((process - air) < 8.6) & (rpm < 1380)
    pwf = (power < 3500) | (power > 9000)
    osf = torque * wear > np.select([product == "L", product == "M"], [11000, 12000], 13000)
    failure = hdf | pwf | osf

    return pd.DataFrame(
        {
            "UDI": np.arange(1, rows + 1),
            "Product ID": [f"{t}{i:05d}" for i, t in enumerate(product)],
            "Type": product,
            "Air temperature [K]": air.round(1),
            "Process temperature [K]": process.round(1),
            "Rotational speed [rpm]": rpm.round(),
            "Torque [Nm]": torque.round(1),
            "Tool wear [min]": wear,
            "Machine failure": failure.astype(int),
            "TWF": 0,
            "HDF": hdf.astype(int),
            "PWF": pwf.astype(int),
            "OSF": osf.astype(int),
            "RNF": 0,
        }
    )


@pytest.fixture
def raw_frame() -> pd.DataFrame:
    return make_ai4i_like()


@pytest.fixture(scope="session")
def trained_artifacts(tmp_path_factory):
    """Run the whole pipeline once (fast mode) and share the outputs."""
    from src.pipeline import run_pipeline

    root = tmp_path_factory.mktemp("run")
    data = root / "raw" / "ai4i2020.csv"
    data.parent.mkdir()
    make_ai4i_like(rows=2000, seed=1).to_csv(data, index=False)

    config = TrainingConfig(
        data_path=data,
        processed_path=root / "processed" / "clean.csv",
        artifacts_dir=root / "artifacts",
        reports_dir=root / "reports",
        cv_folds=3,
        fast=True,
        n_jobs=1,
    )
    report = run_pipeline(config)
    return config, report
