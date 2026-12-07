# Changelog

All notable changes to this project are recorded here. The format follows
[Keep a Changelog](https://keepachangelog.com/en/1.1.0/), and versions follow
[Semantic Versioning](https://semver.org/).

## [Unreleased]

### Added
- *Nothing yet. Add entries here as pull requests merge.*

## [2.0.0] - 2026-12-07

### Added
- Six-step ML pipeline (`src/data`, `src/features`, `src/models`), each step writing its own JSON report and a combined `REPORT.md`.
- Four candidate models (Logistic Regression, SVM, Random Forest, Gradient Boosting) plus a baseline, tuned with 5-fold CV on PR-AUC.
- Physics-informed features (temperature gap, mechanical power, strain) and an ablation study measuring their gain.
- Sigmoid calibration, cost-optimal alert threshold, bootstrap confidence intervals, permutation importance and per-type fairness metrics.
- Per-failure-mode diagnostic models with reliability flags.
- FastAPI service: `/predict`, `/batch`, `/report`, `/metrics`, `/reload`, `/history`, `/monitor`, optional API key, SQLite history and an input-drift check.
- React + TypeScript dashboard served by a Node (Express) server that proxies the API and keeps the key server-side.
- Docker images for the API and the dashboard, plus Docker Compose.
- GitHub Actions CI: pytest, ruff, TypeScript type-check and production build.
- Documentation: README, data guide, pipeline guide, model card, API reference, Git workflow guide.

### Changed
- Replaced the Streamlit dashboard with React + Node.

[Unreleased]: https://github.com/Prashant-Patil98/maintenai/compare/v2.0.0...HEAD
[2.0.0]: https://github.com/Prashant-Patil98/maintenai/releases/tag/v2.0.0
