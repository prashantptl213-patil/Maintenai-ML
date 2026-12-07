# API reference

The model service is a FastAPI app (`src/api/app.py`). When it is running, interactive docs are at
**http://localhost:8000/docs** (Swagger UI) and **/redoc**.

```bash
python -m uvicorn src.api.app:app --port 8000
```

## Authentication

Authentication is optional. If the `API_KEY` environment variable is set, every endpoint except
`/health` and `/ready` requires the header:

```
X-API-Key: <the same value>
```

A missing or wrong key returns **401**. The dashboard's Node server adds this header for you, so the
key never reaches the browser.

## Errors

| Status | When | Body |
|---|---|---|
| 401 | `API_KEY` is set and the header is missing or wrong | `{"detail": "Invalid or missing API key"}` |
| 422 | Request body fails validation | `{"detail": [{"loc": [...], "msg": "..."}]}` |
| 503 | No trained model found | `{"detail": "No model at artifacts/model.joblib. Run python -m src.pipeline first."}` |

Example 422 response, for `type: "X"` and `rpm: -5`:

```json
{
  "detail": [
    { "type": "literal_error", "loc": ["body", "type"], "msg": "Input should be 'L', 'M' or 'H'" },
    { "type": "greater_than_equal", "loc": ["body", "rpm"], "msg": "Input should be greater than or equal to 0" }
  ]
}
```

---

## Health

### `GET /health`

Liveness check. No auth needed.

```json
{ "status": "ok", "version": "2.0.0" }
```

### `GET /ready`

Whether a model is loaded. No auth needed.

```json
{ "ready": true, "model": "Random Forest", "trained_at": "2026-12-07T11:42:00+00:00" }
```

---

## Predictions

### The `Reading` object

| Field | Type | Rules | Meaning |
|---|---|---|---|
| `type` | string | `"L"`, `"M"` or `"H"` | Product quality |
| `air` | number | > 0 and ≤ 1,000 | Air temperature, K |
| `process` | number | > 0 and ≤ 1,000 | Process temperature, K |
| `rpm` | number | 0 – 100,000 | Rotational speed |
| `torque` | number | 0 – 10,000 | Torque, Nm |
| `wear` | number | 0 – 100,000 | Tool wear, minutes |

These limits only reject impossible values. Readings that are possible but unusual are scored, and listed in `out_of_range`.

### `POST /predict`

Scores one reading. The result is also saved to the history.

**Request**

```bash
curl -X POST http://localhost:8000/predict \
  -H "Content-Type: application/json" \
  -H "X-API-Key: $API_KEY" \
  -d '{"type":"L","air":300.5,"process":310.5,"rpm":1380,"torque":58,"wear":215}'
```

**Response** (real output, numbers rounded):

```json
{
  "probability": 0.99,
  "alert": true,
  "threshold": 0.007,
  "risk_level": "critical",
  "recommendation": "Stop and inspect before the next run. Check the likely failure mode first.",
  "failure_modes": [
    { "code": "OSF", "name": "Overstrain failure", "probability": 0.995, "reliable": true },
    { "code": "TWF", "name": "Tool wear failure", "probability": 0.065, "reliable": false },
    { "code": "HDF", "name": "Heat dissipation failure", "probability": 0.0, "reliable": true },
    { "code": "PWF", "name": "Power failure", "probability": 0.0, "reliable": true }
  ],
  "out_of_range": [],
  "drivers": [
    { "feature": "tool_wear_min", "label": "Tool wear (min)", "value": 215.0, "reference": 107.0, "probability_change": 0.985 },
    { "feature": "torque_nm", "label": "Torque (Nm)", "value": 58.0, "reference": 40.1, "probability_change": 0.979 },
    { "feature": "rotational_speed_rpm", "label": "Rotational speed (rpm)", "value": 1380.0, "reference": 1503.0, "probability_change": 0.1 }
  ]
}
```

| Field | Meaning |
|---|---|
| `probability` | Calibrated chance of failure (0–1) |
| `alert` | `true` when `probability ≥ threshold` |
| `threshold` | Cost-optimal alert threshold chosen during training |
| `risk_level` | `low` < threshold ≤ `elevated` < 0.25 ≤ `high` < 0.6 ≤ `critical` |
| `recommendation` | Plain-language next step |
| `failure_modes` | Per-type probabilities. `reliable: false` means the type is hard to predict, so treat it as a hint |
| `out_of_range` | Inputs outside the 1st–99th percentile of the training data (the model is extrapolating) |
| `drivers` | How much the probability drops if that input is reset to its typical (median) value |

### `POST /batch`

Scores 1 – 1,000 readings in one call.

```json
{ "readings": [ { "type": "L", "air": 300, "process": 310, "rpm": 1500, "torque": 40, "wear": 120 } ] }
```

Returns a list of prediction objects in the same order. Batch responses leave out `drivers` to stay fast.

---

## Model

### `GET /metrics`

Headline test metrics and run metadata.

```json
{
  "selected_model": "Random Forest",
  "threshold": 0.007,
  "records": 10000,
  "failures": 339,
  "test": { "pr_auc": 0.884, "roc_auc": 0.982, "precision": 0.317, "recall": 0.971, "brier": 0.0074,
            "confusion_matrix": { "tn": 1790, "fp": 142, "fn": 2, "tp": 66 } },
  "meta": { "version": "2.0.0", "trained_at": "2026-12-07T11:42:00+00:00", "random_state": 42 }
}
```

### `GET /report`

The full six-step training report: the same content as `reports/pipeline_report.json`. The dashboard's
*How it was built* pages are drawn from it.

### `POST /reload`

Loads the newest `model.joblib` from disk without restarting the server. Call it after retraining.

---

## Operations

### `GET /history?limit=500`

The most recent predictions, newest first. `limit` is between 1 and 5,000 (default 500). Each item is
the reading plus its prediction and a `timestamp`.

### `GET /monitor`

The input-drift check. It compares recent inputs with the training data.

```json
{
  "sample_count": 1000,
  "minimum_samples": 30,
  "status": "drift suspected",
  "flagged_features": 1,
  "alert_rate": 0.335,
  "features": [
    { "feature": "process_temp_k", "label": "Process temperature (K)", "training_mean": 310.01,
      "recent_mean": 310.19, "standardized_mean_shift": 0.12, "share_out_of_range": 0.154, "flag": true }
  ]
}
```

A feature is flagged when its mean shifts by more than 1 training standard deviation, **or** when more
than 10 % of recent values fall outside the training data's 1st–99th percentile band. `status` is one of
`insufficient samples`, `stable` or `drift suspected`.
