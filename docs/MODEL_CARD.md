# Model card: MaintenAI failure classifier

A short, standard summary of what the model is, how it was evaluated and where it should and should
not be used. The format follows *Model Cards for Model Reporting* (Mitchell et al., 2019).

## Model details

| | |
|---|---|
| Version | 2.0.0 (trained 2026-12-07) |
| Type | Random Forest classifier, wrapped in sigmoid probability calibration |
| Library | scikit-learn 1.5.2, Python 3.11 |
| Hyper-parameters | `max_depth=14`, `max_features=0.6`, `min_samples_leaf=1`, `class_weight="balanced"` |
| Selected from | Logistic Regression, SVM (RBF), Random Forest, Gradient Boosting (plus a baseline) |
| Selection rule | Highest mean 5-fold cross-validated PR-AUC on the training split |
| Decision threshold | 0.007, chosen on the validation split to minimise expected cost |
| Random seed | 42 |
| Artefact | `artifacts/model.joblib` |

### Inputs

| Input | Unit | Accepted range |
|---|---|---|
| `type` | – | `L`, `M` or `H` |
| `air` | K | > 0 (seen in training: 295.3 – 304.5) |
| `process` | K | > 0 (seen in training: 305.7 – 313.8) |
| `rpm` | rpm | ≥ 0 (seen in training: 1,168 – 2,886) |
| `torque` | Nm | ≥ 0 (seen in training: 3.8 – 76.6) |
| `wear` | min | ≥ 0 (seen in training: 0 – 253) |

Three engineered features (temperature gap, mechanical power, strain) are computed inside the model
pipeline. Unusual values are still scored, but any input outside the 1st–99th percentile of the training
data is listed in `out_of_range`, and the dashboard shows a warning.

### Outputs

- `probability`: the calibrated probability of failure.
- `alert`: `probability ≥ threshold`.
- `risk_level`: `low` (< 0.7 %), `elevated` (< 25 %), `high` (< 60 %) or `critical`.
- `drivers`: per-input what-if sensitivity, i.e. how the probability changes if that input is reset to its training median.
- `failure_modes`: probabilities from the per-type diagnostic models, each with a `reliable` flag.

## Intended use

- **Primary use:** decision support for maintenance planning. It ranks machines by failure risk so
  inspections go where they matter most.
- **Users:** maintenance engineers and planners, and data scientists studying the method.
- **Out of scope:**
  - Safety-critical shutdown decisions.
  - Real plants without re-training and validation on their own data.
  - Forecasting *when* a machine will fail.

## Training data

AI4I 2020 Predictive Maintenance Dataset (UCI, CC BY 4.0). It is **synthetic**: 10,000 readings,
339 failures (3.4 %). Stratified split into 6,000 train / 2,000 validation / 2,000 test.
See [DATA.md](DATA.md).

## Evaluation

All figures are on the **held-out test split** (2,000 machines, 68 failures), scored once.
Confidence intervals come from 500 bootstrap resamples.

| Metric | Value | 95 % CI |
|---|---:|---|
| Recall | 97.1 % (66 / 68) | 93 – 100 % |
| Precision | 31.7 % | 26 – 38 % |
| PR-AUC | 0.884 | 0.81 – 0.95 |
| ROC-AUC | 0.982 | 0.96 – 1.00 |
| Brier score | 0.0074 | – |
| False alarms | 142 of 1,932 healthy | – |
| Expected cost | 384,000 (no model: 3,400,000) | – |

### Performance across groups

| Product type | Test failures | Recall | Precision |
|---|---:|---:|---:|
| H | 3 | 100 % | 12 % |
| L | 41 | 100 % | 34 % |
| M | 24 | 92 % | 36 % |

Group sizes are small, especially H with only 3 failures, so per-group figures are uncertain.

## Decision trade-off

The costs used (50,000 per missed failure, 2,000 per false alarm) are **illustrative**. With these
costs the model raises about 2 false alarms for every real failure it catches, which is cheap
compared with a missed breakdown. If your costs differ, retrain with `--fn-cost` and `--fp-cost`;
the threshold moves accordingly.

## Limitations and risks

- **Synthetic data.** Real sensors drift, fail and have noise this data does not show.
- **Random split.** There is no time order or machine identity, so performance on future data may be lower.
- **Small failure types.** Tool-wear and random failures cannot be told apart reliably (flagged in outputs).
- **What-if drivers are not causal** and not SHAP values. They show sensitivity only.
- **Drift detection is a heuristic.** It flags unusual inputs but cannot measure live accuracy without outcomes.
- **Security.** joblib files can run code when loaded; only load model files produced by this pipeline.

## Ethical considerations

The model makes no decisions about people and uses no personal data. The main risk is
**over-trust**: a "low risk" result is not a safety clearance. The API recommendation text and the
dashboard both say so explicitly.
