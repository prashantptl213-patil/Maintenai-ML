# Contributing to MaintenAI

Thanks for helping. This page covers how to set up, how to propose a change and what a good
pull request looks like. The full Git walkthrough (branches, PRs, conflicts, releases) is in
[docs/GITHUB_GUIDE.md](docs/GITHUB_GUIDE.md).

## Development setup

```bash
git clone https://github.com/Prashant-Patil98/maintenai.git
cd maintenai
python -m venv .venv && .venv/Scripts/activate      # macOS/Linux: source .venv/bin/activate
pip install -r requirements.txt
cd frontend && npm install && cd ..
```

Put the dataset at `data/raw/ai4i2020.csv` (see [docs/DATA.md](docs/DATA.md)), then:

```bash
python -m src.pipeline --fast                       # quick training run
python -m uvicorn src.api.app:app --port 8000       # terminal 1
cd frontend && npm run dev                          # terminal 2 → http://localhost:5173
```

## How to propose a change

1. **Open an issue first** for anything bigger than a typo, so the idea can be discussed before you write code.
2. **Branch from `main`** using `type/short-description`, e.g. `feat/shap-explanations` or `fix/batch-empty-csv`.
3. **Commit** in small steps using [Conventional Commits](https://www.conventionalcommits.org):
   `feat(api): add /explain endpoint`, `fix(dashboard): …`, `docs: …`, `test: …`, `chore: …`.
4. **Open a pull request** into `main` and fill in the template. Link the issue with `Closes #12`.
5. **CI must be green** before merging. PRs are **squash-merged**, so the PR title becomes the commit message.

## Before you push

```bash
python -m pytest                     # all tests pass
python -m ruff check src tests       # no lint errors (ruff check --fix fixes most)
cd frontend && npm run typecheck && npm run build
```

## Code style

**Python**
- Formatting and lint come from `ruff` (config in `pyproject.toml`, 120-character lines).
- Type-hint public functions. Docstrings explain *why*, not what the next line does.
- Keep each pipeline step in its own module, and have it return a report dict.
- Never let the test split influence a modelling choice.

**TypeScript / React**
- `strict` TypeScript; no `any` unless unavoidable.
- One page per file in `src/pages`, with shared pieces in `src/components`.
- Colours come from `src/lib/theme.ts`. Risk is always colour **plus** icon **plus** label.

**Tests**
- New behaviour needs a test. The suite uses synthetic data (`tests/conftest.py`), so it never needs the real dataset.

## Reporting bugs

Use the **Bug report** issue template. Include the steps to reproduce, what you expected and what
happened, plus your OS and Python / Node versions.

## Security

Please don't open a public issue for security problems; contact the maintainer privately instead.
Never commit secrets such as `.env` files or API keys.
