# The data

This page describes the dataset, every column in it, the quality checks it passed and what
exploration revealed. All numbers come from `reports/01_data_collection.json`,
`02_cleaning.json` and `03_eda.json`, which the pipeline writes on every run.

## Source

| | |
|---|---|
| Name | AI4I 2020 Predictive Maintenance Dataset |
| Publisher | UCI Machine Learning Repository |
| Author | Stephan Matzka, HTW Berlin (2020) |
| Licence | [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/): free to use and share, with attribution |
| Link | https://archive.ics.uci.edu/dataset/601/ai4i+2020+predictive+maintenance+dataset |
| Nature | **Synthetic**: generated to mirror real milling-machine telemetry |
| File | `ai4i2020.csv`, about 510 KB, 10,000 rows × 14 columns |
| SHA-256 (of the file used here) | `dc6630cd9b1f0f853922fad78a1b6436570d3f1ec863f1dd5c4340ac56bc8a8e` |

The dataset is **not committed** to this repository. Download it and save it as
`data/raw/ai4i2020.csv`. The pipeline records the file's SHA-256, so every result can be traced
back to the exact bytes it was trained on.

## Data dictionary

| Column | Type | Role | Unique values | Meaning |
|---|---|---|---:|---|
| `UDI` | int | identifier – **dropped** | 10,000 | Row number; has no physical meaning |
| `Product ID` | text | identifier – **dropped** | 10,000 | Serial number; its first letter repeats `Type` |
| `Type` | text | **input** | 3 | Product quality: L (low, 50 %), M (medium, 30 %), H (high, 20 %) |
| `Air temperature [K]` | float | **input** | 93 | Ambient temperature, a random walk around 300 K |
| `Process temperature [K]` | float | **input** | 82 | Machine temperature, roughly air temperature + 10 K |
| `Rotational speed [rpm]` | int | **input** | 941 | Spindle speed, derived from a 2,860 W power target |
| `Torque [Nm]` | float | **input** | 577 | Normally distributed around 40 Nm |
| `Tool wear [min]` | int | **input** | 246 | Minutes of use on the current tool |
| `Machine failure` | int | **target** | 2 | 1 if the machine failed for any reason |
| `TWF` | int | leakage – **excluded** | 2 | Tool wear failure flag |
| `HDF` | int | leakage – **excluded** | 2 | Heat dissipation failure flag |
| `PWF` | int | leakage – **excluded** | 2 | Power failure flag |
| `OSF` | int | leakage – **excluded** | 2 | Overstrain failure flag |
| `RNF` | int | leakage – **excluded** | 2 | Random failure flag |

**Why the five failure flags are excluded:** they are only known *after* a machine has failed.
Feeding them to the model would let it "see the answer", which inflates scores and makes the model
useless in practice. This is called *target leakage*. They are still used, separately, to train
the diagnostic models that guess the *type* of a predicted failure.

## Quality audit (step 2)

Every check runs on every training run and is logged, even when it changes nothing.

| Check | Rows affected | Decision |
|---|---:|---|
| Drop identifier columns (`UDI`, `Product ID`) | – | They have no causal link to failure; keeping them lets a model memorise rows |
| Coerce numeric columns | 0 | Unparseable text becomes missing and is handled below |
| Drop rows without a target label | 0 | A row with no outcome teaches nothing |
| Median-impute missing sensor values | 0 | The median is robust to outliers |
| Remove physically impossible rows | 0 | e.g. temperature ≤ 0 K, negative speed, unknown product type |
| Remove exact duplicates | 0 | Duplicates would over-weight some readings |
| Flag IQR outliers | 487 | **Kept**: see below |
| Audit label consistency | 27 | **Kept as recorded**: see below |

**Result: 10,000 of 10,000 rows kept.** The dataset arrives clean.

### Outliers are signal, not noise

| Sensor | Outliers (1.5 × IQR rule) | Share | Failure rate among outliers |
|---|---:|---:|---:|
| Torque | 69 | 0.7 % | **89.9 %** |
| Rotational speed | 418 | 4.2 % | 8.4 % |
| Air temp., process temp., tool wear | 0 | – | – |

The overall failure rate is 3.4 %. Torque outliers fail almost 9 times in 10, so they are exactly
the situations the model must learn. Removing them, as a generic cleaning recipe would, would
remove most of the signal.

### Label noise

- **9** rows are marked as failures but have no failure-type flag.
- **18** rows have a failure-type flag but are *not* marked as failures.

These are known quirks of the dataset. They are documented and left untouched, because "fixing" labels
without ground truth would just be guessing.

## What exploration showed (step 3)

### Failures are rare

| | Count | Share |
|---|---:|---:|
| Healthy | 9,661 | 96.6 % |
| Failed | 339 | **3.4 %** |

A model that always says "healthy" is 96.6 % accurate and completely useless. That is why
**accuracy is not used**. The project optimises **PR-AUC** (average precision) and
**recall** (the share of failures caught).

### Failure types

| Type | Code | Count |
|---|---|---:|
| Heat dissipation (overheating) | HDF | 115 |
| Overstrain | OSF | 98 |
| Power | PWF | 95 |
| Tool wear | TWF | 46 |
| Random | RNF | 19 |

A single row can have more than one type.

### Product quality matters

| Type | Rows | Failures | Failure rate |
|---|---:|---:|---:|
| L (low) | 6,000 | 235 | **3.9 %** |
| M (medium) | 2,997 | 83 | 2.8 % |
| H (high) | 1,003 | 21 | 2.1 % |

### Which sensors separate failures from healthy machines?

Effect size = (mean of failed − mean of healthy) ÷ pooled standard deviation.

| Sensor | Healthy mean | Failed mean | Effect size |
|---|---:|---:|---:|
| Torque (Nm) | 39.6 | 50.2 | **+0.79** |
| Tool wear (min) | 106.7 | 143.8 | +0.55 |
| Air temperature (K) | 300.0 | 300.9 | +0.45 |
| Process temperature (K) | 310.0 | 310.3 | +0.21 |
| Rotational speed (rpm) | 1,540 | 1,496 | −0.15 |

### Risk is U-shaped

Averages hide the most important pattern. Split torque into ten equal-sized groups and look at the
failure rate in each:

- lowest torque group: **3.8 %**
- middle groups: **0.2 %**
- highest torque group: **18.5 %**

Speed behaves the same way (16.5 % at the low end). Failures happen at *both* extremes, which a
straight-line model cannot capture on its own. This finding motivates two things: the engineered
features in step 4 and the tree-based models in step 5.

<img src="images/pipeline-explore.png" alt="Explore step in the dashboard" width="800" />

### Correlations

- Air and process temperature: **r = 0.88** (the process heats up with the room).
- Speed and torque: **r = −0.88** (fixed power means faster spindles carry less torque).

Pairs this strongly linked carry little extra information *separately*. Their **combinations**
(temperature *gap*, mechanical *power*) carry the physics. See [PIPELINE.md, step 4](PIPELINE.md#4--feature-engineering).

## How the data is split

| Split | Rows | Failures | Failure rate | Used for |
|---|---:|---:|---:|---|
| Train | 6,000 | 203 | 3.38 % | Tuning (5-fold CV), fitting, calibration |
| Validation | 2,000 | 68 | 3.40 % | Choosing the alert threshold only |
| Test | 2,000 | 68 | 3.40 % | Scored **once**, at the very end |

The split is **stratified**, so each part keeps the same failure rate.
