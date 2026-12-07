# The pipeline in depth

The model is built by six steps, each in its own module. Every step answers **why** it exists,
records **how** it was done, and writes its **results** to `reports/0N_*.json`.

```bash
python -m src.pipeline            # full run, about 2–3 minutes
python -m src.pipeline --fast     # small grids, about 1 minute
python -m src.pipeline --help     # all options
```

| Option | Default | Meaning |
|---|---|---|
| `--data` | `data/raw/ai4i2020.csv` | Input CSV |
| `--processed` | `data/processed/ai4i2020_clean.csv` | Where the cleaned table is written |
| `--artifacts` | `artifacts/` | Where `model.joblib` is written |
| `--reports` | `reports/` | Where the JSON reports and `REPORT.md` are written |
| `--fn-cost` | `50000` | Cost of a missed failure |
| `--fp-cost` | `2000` | Cost of a false alarm |
| `--fast` | off | Small search grids for a quick smoke run |

```mermaid
flowchart TD
    raw[(data/raw/ai4i2020.csv)] --> s1[1 · ingestion.py]
    s1 --> s2[2 · cleaning.py] --> clean[(data/processed/…clean.csv)]
    s2 --> s3[3 · eda.py]
    s3 --> s4[4 · engineering.py + preprocessing.py]
    s4 --> s5[5 · candidates.py + training.py]
    s5 --> s6[6 · evaluation.py + failure_modes.py]
    s6 --> model[(artifacts/model.joblib)]
    s6 --> rep[(reports/*.json + REPORT.md)]
```

---

## 1 · Data collection

**Module:** `src/data/ingestion.py`

**Why:** a wrong file, a missing column or a changed schema would silently corrupt every later step.

**How:**
1. Read the CSV with a decoder that tolerates a byte-order mark.
2. Assert that all 12 required columns are present.
3. Fingerprint the file with SHA-256, so results can be traced to the exact bytes.
4. Tag every column as *identifier*, *feature*, *target* or *leakage*.

**Results:** 10,000 rows × 14 columns. 6 usable inputs, 1 target and 5 failure-type flags, which
are excluded as target leakage. See the [data dictionary](DATA.md#data-dictionary).

---

## 2 · Cleaning & data quality

**Module:** `src/data/cleaning.py`

**Why:** a model learns whatever is in the data, mistakes included. Every decision is logged, so the
path from raw file to training table can be audited.

**How:** drop identifiers → coerce types → drop unlabelled rows → median-impute → remove impossible
rows → remove duplicates → flag IQR outliers (kept) → audit labels (kept as recorded).

**Results:**
- 0 of 10,000 rows removed; the file is clean.
- Torque outliers fail **90 %** of the time against 3.4 % overall, so outliers are *signal* and are kept.
- Label noise: 9 failures have no type flag, and 18 type flags have no failure. Both are documented and not altered.

---

## 3 · Exploratory data analysis

**Module:** `src/data/eda.py`

**Why:** understand the problem before modelling it. These findings justify every later choice.

**How:** class balance → failure rate by product type → effect size per sensor → failure rate across
sensor deciles (risk curves) → correlation matrix.

**Results:**
- **Severe imbalance:** 3.4 % failures, so we optimise PR-AUC and recall, not accuracy.
- **Strongest single signal:** torque (effect size +0.79).
- **U-shaped risk:** torque failure rate is 3.8 % in the lowest decile, 0.2 % mid-range and 18.5 % in the highest.
- **Product type matters:** L fails at 3.9 % against 2.1 % for H, so it stays as an input.
- **Strong correlations** (r = ±0.88) suggest that sensor *combinations* carry the physics.

<img src="images/pipeline-explore.png" alt="Explore step" width="800" />

---

## 4 · Feature engineering

**Modules:** `src/features/engineering.py`, `src/features/preprocessing.py`

**Why:** the dataset's failure rules are physical. Encoding the physics directly gives every model,
including a linear one, a fair chance, and keeps explanations meaningful to an engineer.

| New feature | Formula | Targets |
|---|---|---|
| Temperature gap (K) | `process_temp − air_temp` | Heat dissipation failure: a small gap means heat cannot escape |
| Mechanical power (W) | `torque × rpm × 2π / 60` | Power failure: too little *or* too much power |
| Strain (Nm·min) | `torque × tool_wear` | Overstrain failure: a worn tool under high torque |

**Preprocessing:**
- Product type is **one-hot encoded**, so there is no false ordering between L, M and H.
- Numeric columns are **standardised**. Logistic Regression and SVM need this; trees don't care.
- Both transforms live **inside** the model pipeline, so they are re-fitted on each CV fold and never see validation data.

**Results:** mechanical power is the 2nd most informative input by mutual information. The real
proof is the ablation in step 5: the new features add up to **+0.133 PR-AUC**.

---

## 5 · Model building

**Modules:** `src/models/candidates.py`, `src/models/training.py`

**Why:** different model families make different assumptions. Comparing them on equal terms lets the
evidence choose.

**How:**
- **Split:** stratified 60 / 20 / 20 (train / validation / test).
- **Tuning:** grid search with **5-fold stratified CV** on the training split, optimising **PR-AUC**.
- **Imbalance:** `class_weight="balanced"`. No synthetic rows (SMOTE) are invented.
- **Ablation:** each tuned model is re-scored using only the raw sensors.
- **Selection rule:** the highest mean CV PR-AUC wins. The test set plays no part.
- **Calibration:** the winner is wrapped in **sigmoid calibration**, so its probabilities can be trusted.

### The candidates

| Model | Family | Why it's here | Best settings | CV PR-AUC | Raw only | Gain |
|---|---|---|---|---:|---:|---:|
| Baseline | reference | Always predicts the failure rate; the floor | – | 0.034 | – | – |
| Logistic Regression | linear | Fast and transparent; tests whether the physics features make the problem linear | `C=0.1` | 0.496 ± 0.050 | 0.442 | +0.054 |
| SVM (RBF) | kernel | Smooth non-linear boundaries; a middle ground | `C=1, gamma=0.1` | 0.671 ± 0.078 | 0.644 | +0.027 |
| **Random Forest** | bagged trees | Threshold splits match the failure rules; robust | `max_depth=14, max_features=0.6, min_samples_leaf=1` | **0.904 ± 0.022** | 0.771 | **+0.133** |
| Gradient Boosting | boosted trees | Usually the strongest on tabular data | `lr=0.05, max_depth=4, max_iter=200` | 0.882 ± 0.026 | 0.754 | +0.128 |

<img src="images/pipeline-models.png" alt="Models step" width="800" />

**Results:** Random Forest wins (0.904), narrowly ahead of Gradient Boosting (0.882). Both tree models
clearly beat the linear and kernel models, as the U-shaped risk in step 3 predicted.

> On the test set, Gradient Boosting scores slightly higher (0.910 against 0.884). The two are within
> each other's confidence intervals. The choice was locked in **before** the test set was opened, and
> changing it afterwards would be test-set leakage.

---

## 6 · Evaluation

**Modules:** `src/models/evaluation.py`, `src/models/failure_modes.py`

**Why:** a single score hides the trade-offs that matter in a plant: how many failures are caught,
how many false alarms it costs, whether the probabilities are honest, and what it is all worth.

### Choosing the alert threshold

The threshold is chosen on the **validation** split to minimise expected cost:

```
cost = 50,000 × missed failures + 2,000 × false alarms
```

A missed failure costs 25× more than a false alarm, so the optimal threshold is **0.7 %**, far
below the usual 50 %. In plain words: *if there is even a small chance of failure, inspect.*

### Test results (2,000 unseen machines, scored once)

| | Predicted healthy | Predicted failure |
|---|---:|---:|
| **Actually healthy** | 1,790 | 142 (false alarms) |
| **Actually failed** | 2 (missed) | **66 (caught)** |

| Metric | Value | 95 % bootstrap CI |
|---|---:|---|
| Recall (failures caught) | **97.1 %** | 93 – 100 % |
| Precision (alerts that were real) | 31.7 % | 26 – 38 % |
| PR-AUC | 0.884 | 0.81 – 0.95 |
| ROC-AUC | 0.982 | 0.96 – 1.00 |
| Brier score (lower = better calibrated) | 0.0074 | – |
| Accuracy (for reference only) | 92.8 % | – |

| Strategy | Expected cost |
|---|---:|
| Fix after breakdown (no model) | 3,400,000 |
| Inspect every machine | 3,864,000 |
| **MaintenAI** | **384,000 (−89 %)** |

### What drives predictions (permutation importance)

The drop in PR-AUC when each input is randomly shuffled:

| Input | Importance |
|---|---:|
| Rotational speed | 0.403 |
| Temperature gap *(engineered)* | 0.280 |
| Strain *(engineered)* | 0.156 |
| Mechanical power *(engineered)* | 0.144 |
| Tool wear | 0.041 |
| Torque | 0.030 |
| Product type | 0.028 |

Three of the top four inputs are the engineered features.

### Fairness across product types

| Type | Test failures | Recall | Precision |
|---|---:|---:|---:|
| H | 3 | 100 % | 12 % |
| L | 41 | 100 % | 34 % |
| M | 24 | 92 % | 36 % |

### Can it tell the failure type?

A separate small model is trained for each failure type, used only to explain *what kind* of failure
is likely.

| Type | Training examples | Test PR-AUC | Verdict |
|---|---:|---:|---|
| Heat dissipation | 67 | 0.92 | reliable |
| Power | 64 | 1.00 | reliable |
| Overstrain | 57 | 0.99 | reliable |
| Tool wear | 27 | 0.06 | indicative only |
| Random | 11 | – | skipped (too few examples) |

Tool-wear and random failures are close to random in this dataset, and the dashboard labels them
honestly instead of hiding the weakness.

<img src="images/pipeline-evaluation.png" alt="Evaluation step" width="800" />

---

## Outputs

| File | Contents |
|---|---|
| `artifacts/model.joblib` | Bundle: calibrated model, threshold, feature list, per-type diagnostic models, training reference statistics, report |
| `reports/01_…06_*.json` | Machine-readable results of each step |
| `reports/pipeline_report.json` | All steps plus run metadata (versions, seed, runtime, costs) |
| `reports/REPORT.md` | Human-readable summary, regenerated on every run |
