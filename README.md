<div align="center">

<img src="frontend/public/favicon.svg" width="72" alt="MaintenAI logo" />

# MaintenAI

**Predict which machines are about to fail, explain why, and decide when to inspect them.**

An end-to-end predictive-maintenance project: a six-step machine-learning pipeline,
a FastAPI model service and a React + Node dashboard.

[![tests](https://github.com/Prashant-Patil98/maintenai/actions/workflows/test.yml/badge.svg)](https://github.com/Prashant-Patil98/maintenai/actions/workflows/test.yml)
![Python](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)
![scikit-learn](https://img.shields.io/badge/scikit--learn-1.5-F7931E?logo=scikitlearn&logoColor=white)
![FastAPI](https://img.shields.io/badge/FastAPI-0.115-009688?logo=fastapi&logoColor=white)
![React](https://img.shields.io/badge/React-19-61DAFB?logo=react&logoColor=black)
![Node](https://img.shields.io/badge/Node-22-339933?logo=nodedotjs&logoColor=white)
![License](https://img.shields.io/badge/license-MIT-blue)

<img src="docs/images/overview.png" alt="MaintenAI dashboard overview" width="900" />

</div>

---

## Contents

- [Why this project](#why-this-project)
- [Results at a glance](#results-at-a-glance)
- [Features](#features)
- [Screenshots](#screenshots)
- [The data](#the-data)
- [How the model was built](#how-the-model-was-built)
- [Architecture](#architecture)
- [Tech stack](#tech-stack)
- [Project structure](#project-structure)
- [Getting started](#getting-started)
- [Configuration](#configuration)
- [Using the API](#using-the-api)
- [Testing and quality](#testing-and-quality)
- [Roadmap](#roadmap)
- [Limitations](#limitations)
- [Contributing](#contributing)
- [License and acknowledgements](#license-and-acknowledgements)

**Further reading:** [Data](docs/DATA.md) · [Pipeline in depth](docs/PIPELINE.md) · [Model card](docs/MODEL_CARD.md) ·
[API reference](docs/API.md) · [Git & GitHub workflow](docs/GITHUB_GUIDE.md) · [Changelog](CHANGELOG.md)

---

## Why this project

An unplanned machine breakdown stops a production line. Fixing machines only after they
break is expensive, and inspecting every machine all the time is expensive too.

MaintenAI reads five sensor values from a milling machine and answers three questions:

1. **How likely is this machine to fail?** As a calibrated probability, so "30%" really means about 30 in 100.
2. **Why?** It names the readings that push the risk up, compared with a typical machine.
3. **What kind of failure?** Heat, power, overstrain or tool wear.

The alert threshold is not the usual 0.5. It is chosen to **minimise total maintenance cost**,
because a missed failure costs far more than an extra inspection.

> **Note:** the AI4I 2020 dataset is *synthetic*. This is a reference implementation and
> decision-support tool, not a validated industrial safety system.

## Results at a glance

Four model families were compared on equal terms: same folds, same metric, same tuning budget.
The winner was picked on cross-validation only; the test set was scored once, at the end.

| Model | CV PR-AUC | Without new features | Test PR-AUC | Failures caught (test) | Expected cost |
|---|---:|---:|---:|---:|---:|
| Baseline (always "healthy") | 0.034 | – | 0.034 | 0 % | 3,400,000 |
| Logistic Regression | 0.496 ± 0.050 | 0.442 | 0.438 | 76.5 % | 1,242,000 |
| SVM (RBF kernel) | 0.671 ± 0.078 | 0.644 | 0.711 | 85.3 % | 692,000 |
| **Random Forest** ✅ | **0.904 ± 0.022** | 0.771 | 0.884 | **97.1 %** | **384,000** |
| Gradient Boosting | 0.882 ± 0.026 | 0.754 | 0.910 | 97.1 % | 376,000 |

On **2,000 machines it had never seen**, the selected Random Forest:

| | |
|---|---|
| Catches failures | **66 of 68** (recall 97 %, 95 % CI 93–100 %) |
| False alarms | 142 of 1,932 healthy machines (7.3 %) |
| Ranking quality | PR-AUC **0.884** (CI 0.81–0.95), ROC-AUC **0.982** |
| Calibration | Brier score **0.0074** |
| Business impact | Expected cost **384k vs 3.4M** with no model: **89 % saved** |

Every number above comes from [`reports/REPORT.md`](reports/REPORT.md), which the pipeline
regenerates on each training run.

## Features

**Machine learning**
- Six clear pipeline steps, one module each, and every step writes its own JSON report.
- Leakage-safe preprocessing: scalers and encoders are fitted inside each CV fold.
- Physics-informed features (temperature gap, mechanical power, strain), with an ablation study proving they help.
- Four model families tuned with 5-fold grid search on PR-AUC, plus a baseline.
- Sigmoid calibration, a cost-optimal alert threshold and bootstrap confidence intervals.
- Explanations: permutation importance (global) and what-if drivers (per machine).
- Per-failure-mode diagnostic models, with honest "unreliable" flags where data is too thin.

**Service and dashboard**
- FastAPI with input validation, an optional API key, hot model reload and a SQLite history.
- An input-drift check that warns when new readings stop looking like the training data.
- React dashboard: check one machine, upload a fleet CSV, browse history, and walk through all six steps.
- The Node server proxies the API and injects the key server-side, so it never reaches the browser.
- Docker Compose for both services, and CI that runs tests, lint, type-check and build.

## Screenshots

| Check a machine | Check a fleet |
|---|---|
| <img src="docs/images/check-machine.png" alt="Check a single machine" /> | <img src="docs/images/check-fleet.png" alt="Score a fleet from CSV" /> |
| **How it was built (step 5: models)** | **History and drift** |
| <img src="docs/images/pipeline-models.png" alt="Model comparison step" /> | <img src="docs/images/history.png" alt="History and drift page" /> |

More screenshots, including the mobile layout, are in [`docs/images`](docs/images).

## The data

| | |
|---|---|
| Dataset | [AI4I 2020 Predictive Maintenance Dataset](https://archive.ics.uci.edu/dataset/601/ai4i+2020+predictive+maintenance+dataset), UCI Machine Learning Repository |
| Author | S. Matzka (2020) · licence **CC BY 4.0** |
| Size | 10,000 rows × 14 columns, no missing values, no duplicates |
| Inputs | Product type (L/M/H), air temperature, process temperature, rotational speed, torque, tool wear |
| Target | `Machine failure` (1 = failed): **339 failures (3.4 %)** |
| Excluded | `UDI`, `Product ID` (identifiers) and the five failure-mode flags (they leak the answer) |

Failures by type: overheating 115 · overstrain 98 · power 95 · tool wear 46 · random 19.
The full data dictionary, quality audit and EDA findings are in **[docs/DATA.md](docs/DATA.md)**.

## How the model was built

```mermaid
flowchart LR
    A[1 · Collect<br/>load & verify] --> B[2 · Clean<br/>audit quality]
    B --> C[3 · Explore<br/>find patterns]
    C --> D[4 · Features<br/>add physics]
    D --> E[5 · Models<br/>tune & compare 4]
    E --> F[6 · Evaluate<br/>test once]
    F --> G[(model.joblib<br/>+ reports)]
```

| Step | Module | What happens | Key result |
|---|---|---|---|
| 1 · Collect | `src/data/ingestion.py` | Load the CSV, check the schema, record a SHA-256 checksum, tag each column's role | 10,000 rows; 5 leakage columns identified |
| 2 · Clean | `src/data/cleaning.py` | Coerce types, impute, remove impossible rows and duplicates, flag outliers, audit labels | 0 rows removed; torque outliers fail 90 % of the time, so they are **kept** |
| 3 · Explore | `src/data/eda.py` | Class balance, effect sizes, risk across each sensor's range, correlations | 3.4 % failures; risk is **U-shaped** in torque and speed |
| 4 · Features | `src/features/engineering.py` | Temperature gap, mechanical power, strain; one-hot encoding; scaling | New features add up to **+0.13 PR-AUC** |
| 5 · Models | `src/models/` | Stratified 60/20/20 split, grid search with 5-fold CV, ablation, calibration | Random Forest wins with CV PR-AUC 0.904 |
| 6 · Evaluate | `src/models/evaluation.py` | Cost-optimal threshold, test metrics, bootstrap CIs, importance, fairness | 97 % recall, 89 % cost saving |

Each step's *why*, *how* and results are explained in **[docs/PIPELINE.md](docs/PIPELINE.md)**.
The model's intended use, metrics and caveats are in the **[model card](docs/MODEL_CARD.md)**.

## Architecture

```mermaid
flowchart LR
    subgraph Browser
        UI[React dashboard]
    end
    subgraph Node["Node server (Express) :3000"]
        Static[serves dist/]
        Proxy["/api proxy<br/>adds X-API-Key"]
    end
    subgraph Python["FastAPI :8000"]
        API[routes + validation]
        SVC[prediction service<br/>drivers, drift]
        DB[(SQLite history)]
    end
    Model[(artifacts/model.joblib)]
    Pipeline[python -m src.pipeline] -->|trains| Model
    UI --> Static
    UI -->|/api/*| Proxy --> API --> SVC --> Model
    SVC --> DB
```

- **Training** is offline. `python -m src.pipeline` writes `artifacts/model.joblib` and `reports/`.
- **Serving:** FastAPI loads the model bundle once and caches it. `POST /reload` picks up a new one without a restart.
- **The browser never talks to FastAPI directly.** The Node server forwards `/api/*` and attaches the API key, so the secret stays on the server.

## Tech stack

| Layer | Tools |
|---|---|
| ML | Python 3.11, pandas, NumPy, scikit-learn, joblib |
| API | FastAPI, Pydantic, Uvicorn, SQLite |
| Frontend | React 19, TypeScript, Vite, Recharts, React Router, lucide-react, Papa Parse |
| Web server | Node 22, Express 5, http-proxy-middleware |
| Quality | pytest, ruff, `tsc`, GitHub Actions |
| Deployment | Docker, Docker Compose |

## Project structure

```
maintenai/
├── data/
│   ├── raw/                     ← put ai4i2020.csv here (not committed)
│   └── processed/               ← cleaned table written by step 2 (not committed)
├── src/                         ← all Python, organised by pipeline step
│   ├── config.py                paths, column names, costs, split sizes
│   ├── data/                    ingestion.py · cleaning.py · eda.py          (steps 1–3)
│   ├── features/                engineering.py · preprocessing.py           (step 4)
│   ├── models/                  candidates.py · training.py · evaluation.py
│   │                            failure_modes.py                            (steps 5–6)
│   ├── pipeline.py              runs steps 1–6 end to end (CLI)
│   ├── reporting.py             writes reports/*.json and REPORT.md
│   └── api/                     app.py · schemas.py · service.py · storage.py
├── frontend/
│   ├── server/index.mjs         Express: static files + /api proxy
│   ├── src/
│   │   ├── pages/               Overview · Predict · Batch · Monitoring · Pipeline
│   │   │   └── pipeline/        one component per pipeline step
│   │   ├── components/          layout, cards, charts, tables
│   │   ├── lib/                 API client, types, theme, formatters
│   │   └── styles.css           design system
│   └── Dockerfile
├── reports/                     ← generated results (committed so they show on GitHub)
├── artifacts/                   ← generated model and history (not committed)
├── tests/                       ← pytest suite on synthetic data
├── docs/                        ← documentation and screenshots
├── .github/                     ← CI workflow, PR and issue templates
├── Dockerfile · compose.yaml · requirements.txt · pyproject.toml
└── README.md · CONTRIBUTING.md · CHANGELOG.md · LICENSE
```

## Getting started

### Prerequisites

- **Python 3.11** and **Node.js 22** (20.19+ also works)
- Git
- Optionally, Docker Desktop

### 1. Clone and install

```bash
git clone https://github.com/Prashant-Patil98/maintenai.git
cd maintenai

python -m venv .venv
# Windows:  .\.venv\Scripts\Activate.ps1
# macOS/Linux:  source .venv/bin/activate
pip install -r requirements.txt

cd frontend && npm install && cd ..
```

### 2. Get the data

Download the dataset from the [UCI page](https://archive.ics.uci.edu/dataset/601/ai4i+2020+predictive+maintenance+dataset),
unzip it and save the file as **`data/raw/ai4i2020.csv`**.

### 3. Train

```bash
python -m src.pipeline          # about 2–3 minutes; writes artifacts/ and reports/
python -m src.pipeline --fast   # about 1 minute, with small grids (smoke test)
```

### 4. Run

```bash
# terminal 1 – model API
python -m uvicorn src.api.app:app --port 8000

# terminal 2 – dashboard (development, hot reload)
cd frontend
npm run dev
```

Open the dashboard at **http://localhost:5173** and the interactive API docs at **http://localhost:8000/docs**.

To serve the production build instead, run `npm run build`, then `npm start`, and open http://localhost:3000.

### Or run everything with Docker

```bash
python -m src.pipeline      # train first, because the containers mount ./artifacts
docker compose up --build   # API on :8000, dashboard on :3000
```

## Configuration

| Variable | Used by | Default | Purpose |
|---|---|---|---|
| `API_KEY` | API **and** Node server | *(empty: no auth)* | Shared secret. The API requires `X-API-Key`; Node adds it automatically |
| `API_URL` | Node server / Vite | `http://localhost:8000` | Where the FastAPI service lives |
| `PORT` | Node server | `3000` | Dashboard port |
| `MODEL_PATH` | API | `artifacts/model.joblib` | Model bundle to load |
| `DB_PATH` | API | `artifacts/history.db` | SQLite file for prediction history |
| `N_JOBS` | Pipeline | `-1` (all cores) | Parallel jobs during tuning |

Training costs can be changed from the command line:

```bash
python -m src.pipeline --fn-cost 80000 --fp-cost 1500
```

## Using the API

```bash
curl -X POST http://localhost:8000/predict \
  -H "Content-Type: application/json" \
  -d '{"type": "L", "air": 300.5, "process": 310.5, "rpm": 1380, "torque": 58, "wear": 215}'
```

```json
{
  "probability": 0.99,
  "alert": true,
  "threshold": 0.007,
  "risk_level": "critical",
  "recommendation": "Stop and inspect before the next run. Check the likely failure mode first.",
  "failure_modes": [{ "code": "OSF", "name": "Overstrain failure", "probability": 0.995, "reliable": true }],
  "drivers": [{ "label": "Tool wear (min)", "value": 215.0, "reference": 107.0, "probability_change": 0.98 }]
}
```

| Method | Path | Purpose |
|---|---|---|
| GET | `/health`, `/ready` | Liveness; is a model loaded? |
| POST | `/predict` | One reading → probability, risk level, drivers, failure modes |
| POST | `/batch` | Up to 1,000 readings |
| GET | `/report`, `/metrics` | Full training report; headline metrics |
| POST | `/reload` | Load a freshly trained model |
| GET | `/history`, `/monitor` | Recent predictions; input-drift check |

The full reference, with every field, error code and example, is in **[docs/API.md](docs/API.md)**.

## Testing and quality

```bash
python -m pytest                 # 22 tests; trains on synthetic data, no dataset needed
python -m ruff check src tests   # lint
cd frontend && npm run typecheck && npm run build
```

[GitHub Actions](.github/workflows/test.yml) runs all of these on every push and pull request.

## Roadmap

Planned improvements, roughly in priority order. Each one would make a good first pull request; see [CONTRIBUTING.md](CONTRIBUTING.md).

**Model and data**
- [ ] Time-based and machine-grouped validation splits (needs data with timestamps or machine IDs)
- [ ] SHAP explanations alongside the what-if drivers
- [ ] Remaining-useful-life (time-to-failure) regression, not just "fails now or not"
- [ ] Try LightGBM / XGBoost and a small neural network as extra candidates
- [ ] Experiment tracking with MLflow (parameters, metrics, model registry)
- [ ] Data validation with a schema library (pandera or Great Expectations)

**Product**
- [ ] Real-time sensor stream ingestion (MQTT or Kafka) with live updates in the dashboard
- [ ] Email or Slack alerts when a machine turns critical
- [ ] Record the real outcome of each alert, to measure live precision and recall
- [ ] User accounts and roles in place of the shared API key
- [ ] Dark mode and translations in the dashboard

**Engineering**
- [ ] Frontend unit tests (Vitest) and end-to-end tests (Playwright) in CI
- [ ] Load pages on demand to shrink the JavaScript bundle
- [ ] PostgreSQL in place of SQLite, plus Alembic migrations
- [ ] Cloud deployment (e.g. Render, Fly.io or Azure Container Apps) with HTTPS
- [ ] Pre-commit hooks for ruff and type-checking
- [ ] Container image publishing to GitHub Container Registry on each release

## Limitations

- **Synthetic data.** Results must be re-validated on real plant data before anyone acts on them.
- **Random split.** It ignores time order and machine identity, so scores may be optimistic for future data.
- **Current state, not a forecast.** The model classifies the present operating state; it does not predict *when* a failure will happen.
- **Local explanations are what-if checks,** not SHAP values and not causal claims.
- **The drift check is a heuristic.** True performance monitoring needs the real outcomes.
- **Demo-grade service.** It uses a single shared key and SQLite. Production needs real auth, TLS, rate limiting and monitoring.
- **Only load model files you trust.** joblib files can run code when loaded.

## Contributing

Contributions are welcome. Read **[CONTRIBUTING.md](CONTRIBUTING.md)** for the branch naming,
commit style and pull-request checklist. The step-by-step Git workflow (branches, PRs, merges and
releases) is in **[docs/GITHUB_GUIDE.md](docs/GITHUB_GUIDE.md)**.

## License and acknowledgements

- Code: [MIT License](LICENSE).
- Data: *AI4I 2020 Predictive Maintenance Dataset*, S. Matzka, UCI Machine Learning Repository,
  licensed [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). If you use the data, cite:

  > S. Matzka, "Explainable Artificial Intelligence for Predictive Maintenance Applications,"
  > *2020 Third International Conference on Artificial Intelligence for Industries (AI4I)*, 2020, pp. 69–74.
