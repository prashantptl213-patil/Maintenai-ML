# MaintenAI - Training Report

_Generated automatically on 2026-12-07T11:42:00+00:00 by `python -m src.pipeline` (v2.0.0, scikit-learn 1.5.2, 143.6s)._

## Headline

| Selected model | Threshold | Test PR-AUC | Test ROC-AUC | Recall | Precision | Brier |
|---|---|---|---|---|---|---|
| Random Forest | 0.007 | 0.884 | 0.982 | 97.1% | 31.7% | 0.0074 |

## Step 1 - Data collection

**Why.** Validate the source before anything else: a wrong file, a missing column or a changed schema would silently corrupt every later step.

**How.**

1. Read the CSV with a BOM-tolerant UTF-8 decoder.
2. Assert that all 12 required columns are present.
3. Fingerprint the file (SHA-256) so results are traceable to the exact bytes.
4. Classify each column as identifier, feature, target or leakage.

**Results.**

- 10,000 rows x 14 columns loaded.
- 6 usable sensor/process features, 1 binary target and 5 failure-mode flags.
- Failure-mode flags (TWF, HDF, PWF, OSF, RNF) are outcomes, not inputs - they are excluded from modelling to avoid target leakage.

| Column | Role | Type | Unique | Description |
|---|---|---|---|---|
| UDI | identifier | int64 | 10000 | Row number. Carries no physical meaning - dropped. |
| Product ID | identifier | object | 10000 | Serial number; its first letter repeats `Type` - dropped. |
| Type | feature | object | 3 | Product quality variant: L, M or H. |
| Air temperature [K] | feature | float64 | 93 | Ambient temperature, random walk around 300 K. |
| Process temperature [K] | feature | float64 | 82 | Machine temperature, air temperature + ~10 K. |
| Rotational speed [rpm] | feature | int64 | 941 | Spindle speed derived from a 2860 W power target. |
| Torque [Nm] | feature | float64 | 577 | Normally distributed around 40 Nm. |
| Tool wear [min] | feature | int64 | 246 | Minutes of use on the current tool. |
| Machine failure | target | int64 | 2 | 1 if the machine failed for any reason. |
| TWF | leakage | int64 | 2 | Tool wear failure flag - only known after the failure, never a model input. |
| HDF | leakage | int64 | 2 | Heat dissipation failure flag - only known after the failure, never a model input. |
| PWF | leakage | int64 | 2 | Power failure flag - only known after the failure, never a model input. |
| OSF | leakage | int64 | 2 | Overstrain failure flag - only known after the failure, never a model input. |
| RNF | leakage | int64 | 2 | Random failure flag - only known after the failure, never a model input. |

Source: [AI4I 2020 Predictive Maintenance Dataset](https://archive.ics.uci.edu/dataset/601/ai4i+2020+predictive+maintenance+dataset) - CC BY 4.0. SHA-256 `dc6630cd9b1f0f85...`

## Step 2 - Cleaning & data quality

**Why.** A model is only as trustworthy as its inputs. Every cleaning decision is logged so the transformation from raw file to training table is fully auditable.

**How.**

1. Drop identifier columns (UDI, Product ID)
2. Coerce numeric columns
3. Drop rows without a target label
4. Median-impute missing sensor values
5. Remove physically impossible rows
6. Remove exact duplicate records
7. Flag IQR outliers (kept)
8. Audit label consistency (kept as recorded)

**Results.**

- 0 of 10,000 rows removed - the dataset arrives clean (no gaps, no duplicates).
- Torque outliers fail at 90% versus 3.4% overall - outliers are signal, so they are kept.
- Speed outliers (418 rows) fail at 8%.
- Label noise: 9 failures have no mode flag and 18 mode flags have no failure - documented, not altered.

| Action | Rows affected | Decision |
|---|---|---|
| Drop identifier columns (UDI, Product ID) | 0 | Row numbers and serials have no causal link to failure; keeping them lets a model memorise rows instead of learning physics. |
| Coerce numeric columns | 0 | Text that cannot be parsed as a number becomes missing and is handled below. |
| Drop rows without a target label | 0 | A row with no outcome cannot teach a supervised model anything. |
| Median-impute missing sensor values | 0 | Median is robust to the skewed tails of rpm and torque. (AI4I has no gaps - this guards against future files.) |
| Remove physically impossible rows | 0 | Unknown product types, Kelvin <= 0, negative speed/torque/wear or a non-binary label indicate a sensor or logging fault. |
| Remove exact duplicate records | 0 | Duplicates over-weight some readings and can leak between train and test. |
| Flag IQR outliers (kept) | 487 | Extreme torque and speed are the failure signal itself; removing them would delete the very cases the model must catch. See the outlier table. |
| Audit label consistency (kept as recorded) | 27 | The official `Machine failure` label is used unchanged. Mismatches are documented label noise in AI4I (mostly random failures) and are too few to justify relabelling. |

Outlier audit (IQR rule, outliers kept):

| Feature | Outliers | Failure rate in outliers | Overall |
|---|---|---|---|
| air_temp_k | 0 | 0.0% | 3.4% |
| process_temp_k | 0 | 0.0% | 3.4% |
| rotational_speed_rpm | 418 | 8.4% | 3.4% |
| torque_nm | 69 | 89.9% | 3.4% |
| tool_wear_min | 0 | 0.0% | 3.4% |

## Step 3 - Exploratory data analysis

**Why.** Understand the problem before modelling it: how imbalanced the target is, which sensors separate failures from normal operation, and which relationships are non-linear. These findings justify the feature and model choices that follow.

**How.**

1. Measure class balance and failure rate per product type.
2. Compare each sensor's distribution for failed vs healthy machines (effect size).
3. Plot failure rate across sensor deciles to reveal non-linear risk zones.
4. Inspect the correlation matrix for redundancy.

**Results.**

- Severe imbalance: only 3.4% of records are failures (339 of 10,000). Accuracy is therefore meaningless - a model that never predicts failure scores ~97%. We optimise PR-AUC and recall instead.
- Strongest single separator is Torque (Nm) (effect size +0.79).
- Risk is U-shaped, not linear: failure rate is 3.8% in the lowest torque decile, 0.2% mid-range and 18.5% in the highest; for speed it is 16.5% at the low end. Linear models will struggle unless we engineer features - tree ensembles should not.
- Low-quality (L) products fail at 3.9% vs 2.1% for H - product type stays in as a feature.
- Air and process temperature are highly correlated (r = 0.88); speed and torque are strongly anti-correlated (r = -0.88). Their *combinations* (gap, power) carry the physics - motivating step 4.

| Feature | Mean (healthy) | Mean (failure) | Effect size |
|---|---|---|---|
| Torque (Nm) | 39.63 | 50.17 | +0.79 |
| Tool wear (min) | 106.69 | 143.78 | +0.55 |
| Air temperature (K) | 299.97 | 300.89 | +0.45 |
| Process temperature (K) | 310.00 | 310.29 | +0.21 |
| Rotational speed (rpm) | 1540.26 | 1496.49 | -0.15 |

## Step 4 - Feature engineering

**Why.** EDA showed risk depends on sensor *combinations* and is non-linear. Encoding the underlying physics as features hands that knowledge to every model and keeps the explanations meaningful to a maintenance engineer.

**How.**

1. Derive temperature gap, mechanical power and strain from the raw sensors.
2. One-hot encode product type (no false ordering between L, M and H).
3. Standardise numeric columns - required by Logistic Regression and SVM, harmless for trees. Scalers are fitted on the training split only.
4. Score every feature with mutual information against the target.

**Results.**

- Most informative feature: Torque (Nm) (MI 0.0465, raw).
- 1 of the top 3 features by mutual information is engineered.
- Note the gap between mutual information and linear correlation for power: its relationship with failure is two-sided (too low AND too high), which a correlation coefficient cannot see.
- The ablation study in step 5 measures the actual model gain from these features.

| Feature | Formula | Targets | Why |
|---|---|---|---|
| Temperature gap (K) | `process_temp_k - air_temp_k` | Heat dissipation failure (HDF) | A small gap between machine and ambient temperature means heat cannot escape. |
| Mechanical power (W) | `torque_nm x rotational_speed_rpm x 2pi / 60` | Power failure (PWF) | Mechanical power outside a safe band overloads or under-drives the spindle. |
| Strain - torque x wear (Nm.min) | `torque_nm x tool_wear_min` | Overstrain failure (OSF) | A worn tool under high torque is the classic overstrain condition. |

| Feature | Kind | Mutual information | abs(correlation) |
|---|---|---|---|
| Torque (Nm) | raw | 0.0465 | 0.191 |
| Mechanical power (W) | engineered | 0.0444 | 0.176 |
| Rotational speed (rpm) | raw | 0.0348 | 0.044 |
| Strain - torque x wear (Nm.min) | engineered | 0.0342 | 0.190 |
| Tool wear (min) | raw | 0.0132 | 0.105 |
| Temperature gap (K) | engineered | 0.0112 | 0.112 |
| Air temperature (K) | raw | 0.0071 | 0.083 |
| Process temperature (K) | raw | 0.0034 | 0.036 |

| Split | Rows | Failures | Failure rate |
|---|---|---|---|
| train | 6000 | 203 | 3.38% |
| validation | 2000 | 68 | 3.40% |
| test | 2000 | 68 | 3.40% |

## Step 5 - Model building

**Why.** Different model families encode different assumptions about the data. Comparing four of them on equal terms - same folds, same metric, same tuning budget - lets the evidence choose, not habit.

**How.**

1. Stratified 60/20/20 split; all tuning uses 5-fold CV on the training split.
2. Grid search per model, optimising PR-AUC (average precision).
3. Class imbalance handled with balanced class weights (no synthetic oversampling).
4. Ablation: each tuned model re-scored on raw features only.
5. Selected model wrapped in sigmoid calibration so its probabilities are honest.
6. Selection rule: highest mean CV PR-AUC - the test set plays no part.

**Results.**

- Every model clears the baseline PR-AUC of 0.034 (the failure rate) by a wide margin.
- Winner: Random Forest - CV PR-AUC 0.904.
- Feature engineering helps Random Forest most: 0.771 -> 0.904 (+0.133).
- Logistic Regression reaches 0.496: the engineered features let a linear model see some of the physics, but the threshold-shaped failure rules still favour trees.

| Model | Family | CV PR-AUC | Raw-only CV | FE gain | Test PR-AUC | Test recall | Best params |
|---|---|---|---|---|---|---|---|
| Baseline (prior) | Reference | 0.034 +/- 0.000 | - | - | 0.034 | 0.0% | - |
| Logistic Regression | Linear | 0.496 +/- 0.050 | 0.442 | +0.054 | 0.438 | 76.5% | C=0.1 |
| Support Vector Machine (RBF) | Kernel | 0.671 +/- 0.078 | 0.644 | +0.027 | 0.711 | 85.3% | C=1.0, gamma=0.1 |
| **Random Forest** | Bagged trees | 0.904 +/- 0.022 | 0.771 | +0.133 | 0.884 | 97.1% | max_depth=14, max_features=0.6, min_samples_leaf=1 |
| Gradient Boosting (Histogram) | Boosted trees | 0.882 +/- 0.026 | 0.754 | +0.128 | 0.910 | 97.1% | class_weight=None, learning_rate=0.05, max_depth=4, max_iter=200 |

**Selection.** Random Forest has the highest cross-validated PR-AUC (0.904 +/- 0.022), ahead of Gradient Boosting (Histogram) (0.882).

Why each model was tried:

- **Baseline (prior)** - Always predicts the overall failure rate. Any real model must beat this floor.
- **Logistic Regression** - Fast, transparent and well-calibrated. If engineered features capture the physics, even a linear model should do reasonably - a good interpretability anchor.
- **Support Vector Machine (RBF)** - The RBF kernel draws smooth non-linear boundaries in a low-dimensional space - a strong middle ground between linear models and trees on 9 features.
- **Random Forest** - Trees split on thresholds - exactly how the AI4I failure rules work. Averaging hundreds of de-correlated trees keeps variance low with little tuning.
- **Gradient Boosting (Histogram)** - Builds trees sequentially, each correcting the last - usually the most accurate family on tabular data. scikit-learn's histogram version is LightGBM-style fast.

## Step 6 - Evaluation

**Why.** A single score hides the trade-offs that matter in a plant. We measure ranking quality, decision quality at a cost-optimal threshold, probability calibration, statistical uncertainty and money - all on data the model has never seen.

**How.**

1. Choose the alert threshold on the validation split by minimising expected cost.
2. Score the held-out test split exactly once.
3. Bootstrap the test set 500 times for 95% confidence intervals.
4. Check calibration with a reliability curve and the Brier score.
5. Explain with permutation importance (PR-AUC drop when a feature is shuffled).
6. Check recall per product type and train per-failure-mode diagnostic models.

**Results.**

- On 2,000 unseen machines the model catches 66 of 68 failures (recall 97%) with 142 false alarms (precision 32%).
- PR-AUC 0.884, ROC-AUC 0.982, Brier 0.0074 - strong ranking and well-calibrated probabilities.
- Cost-optimal threshold is 0.007, far below 0.5: a missed failure costs 25x a false alarm, so the model should err towards alerting.
- Expected cost 384,000 vs 3,400,000 with no model and 3,864,000 for inspecting everything - saving 89%.
- Accuracy is 92.8%, but remember a do-nothing model scores 96.6%; recall and PR-AUC are the honest measures.

Confusion matrix (test):

|  | Predicted healthy | Predicted failure |
|---|---|---|
| Actual healthy | 1790 | 142 |
| Actual failure | 2 | 66 |

95% bootstrap confidence intervals:

| Metric | Low | High |
|---|---|---|
| pr_auc | 0.809 | 0.947 |
| roc_auc | 0.959 | 0.997 |
| recall | 0.931 | 1.000 |
| precision | 0.260 | 0.380 |

Business view (test split):

| Strategy | Expected cost |
|---|---|
| Do nothing (run to failure) | 3,400,000 |
| Inspect every machine | 3,864,000 |
| MaintenAI (Random Forest) | **384,000** |

Permutation importance (PR-AUC drop):

| Feature | Importance | Std |
|---|---|---|
| Rotational speed (rpm) | 0.4034 | 0.0648 |
| Temperature gap (K) | 0.2801 | 0.0392 |
| Strain - torque x wear (Nm.min) | 0.1564 | 0.0078 |
| Mechanical power (W) | 0.1437 | 0.0146 |
| Tool wear (min) | 0.0409 | 0.0070 |
| Torque (Nm) | 0.0303 | 0.0131 |
| Product type | 0.0275 | 0.0078 |
| Air temperature (K) | -0.0190 | 0.0059 |
| Process temperature (K) | -0.0209 | 0.0068 |

Failure-mode diagnostic models:

| Mode | Name | Train examples | Test PR-AUC | Status |
|---|---|---|---|---|
| TWF | Tool wear failure | 27 | 0.058 | indicative only |
| HDF | Heat dissipation failure | 67 | 0.920 | reliable |
| PWF | Power failure | 64 | 1.000 | reliable |
| OSF | Overstrain failure | 57 | 0.987 | reliable |
| RNF | Random failure | 11 | - | skipped |

## Limitations

- AI4I is synthetic; real plants need validation on their own data before any decision relies on this.
- A random split ignores time order and machine identity, so results may be optimistic for future data.
- Costs (50k per missed failure, 2k per false alarm) are illustrative - set your own with `--fn-cost` / `--fp-cost`.
- The model classifies the current state; it does not forecast time-to-failure.
