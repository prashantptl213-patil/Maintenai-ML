"""
MaintenAI - predictive maintenance on the AI4I 2020 benchmark.

The package is organised the same way the machine-learning workflow runs,
so you can read it top to bottom:

    src/config.py                  paths, column names and every tunable constant
    src/data/ingestion.py          Step 1 - data collection & schema checks
    src/data/cleaning.py           Step 2 - cleaning & data-quality audit
    src/data/eda.py                Step 3 - exploratory data analysis
    src/features/engineering.py    Step 4 - physics-informed feature engineering
    src/features/preprocessing.py           encoding & scaling (fit on train only)
    src/models/candidates.py       Step 5 - the four candidate models and why
    src/models/training.py                  tuning, ablation, calibration
    src/models/evaluation.py       Step 6 - metrics, threshold, curves, importance
    src/models/failure_modes.py             per-mode diagnostic models
    src/pipeline.py                runs every step end to end
    src/reporting.py               writes reports/*.json and reports/REPORT.md
    src/api/                       FastAPI service that serves the trained model
"""

__version__ = "2.0.0"
