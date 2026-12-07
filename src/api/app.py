"""
MaintenAI HTTP API.

    uvicorn src.api.app:app --port 8000

Interactive docs at http://localhost:8000/docs.

Authentication is a single shared key in the `X-API-Key` header, enabled by
setting the API_KEY environment variable. That is fine for a local demo; a
real deployment needs per-user auth, TLS and rate limiting in front of it.
"""

from __future__ import annotations

import os
import secrets

from fastapi import Depends, FastAPI, Header, HTTPException, Query
from fastapi.responses import JSONResponse

from src import __version__
from src.api import service, storage
from src.api.schemas import BatchRequest, Prediction, Reading

app = FastAPI(
    title="MaintenAI",
    version=__version__,
    description="Failure-risk classification for milling machines, trained on the AI4I 2020 benchmark.",
)


# --------------------------------------------------------------------------- #
# Plumbing
# --------------------------------------------------------------------------- #


def require_api_key(x_api_key: str = Header(default="")) -> None:
    expected = os.getenv("API_KEY", "")
    if expected and not secrets.compare_digest(expected, x_api_key):
        raise HTTPException(status_code=401, detail="Invalid or missing API key")


@app.exception_handler(service.ModelNotReady)
async def _model_not_ready(_, error: service.ModelNotReady):
    return JSONResponse(status_code=503, content={"detail": str(error)})


@app.exception_handler(ValueError)
async def _bad_values(_, error: ValueError):
    return JSONResponse(status_code=422, content={"detail": str(error)})


protected = [Depends(require_api_key)]


# --------------------------------------------------------------------------- #
# Health
# --------------------------------------------------------------------------- #


@app.get("/health", tags=["health"])
def health() -> dict:
    """Liveness - the process is up."""
    return {"status": "ok", "version": __version__}


@app.get("/ready", tags=["health"])
def ready() -> dict:
    """Readiness - a model is loaded and can serve predictions."""
    bundle = service.load_bundle()
    return {"ready": True, "model": bundle["model_name"], "trained_at": bundle["report"]["meta"]["trained_at"]}


# --------------------------------------------------------------------------- #
# Predictions
# --------------------------------------------------------------------------- #


@app.post("/predict", response_model=Prediction, dependencies=protected, tags=["predict"])
def predict_one(reading: Reading) -> dict:
    """Score a single reading, with what-if drivers explaining the result."""
    result = service.predict([reading.to_feature_row()], explain=True)[0]
    storage.save_predictions([reading.model_dump()], [result])
    return result


@app.post("/batch", response_model=list[Prediction], dependencies=protected, tags=["predict"])
def predict_batch(request: BatchRequest) -> list[dict]:
    """Score up to 1,000 readings in one call (no per-row explanations)."""
    results = service.predict([r.to_feature_row() for r in request.readings])
    storage.save_predictions([r.model_dump() for r in request.readings], results)
    return results


# --------------------------------------------------------------------------- #
# Model insight
# --------------------------------------------------------------------------- #


@app.get("/report", dependencies=protected, tags=["model"])
def full_report() -> dict:
    """The complete six-step training report that ships with the model."""
    return service.load_bundle()["report"]


@app.get("/metrics", dependencies=protected, tags=["model"])
def headline_metrics() -> dict:
    """Short summary: selected model, threshold and test metrics."""
    bundle = service.load_bundle()
    return {**bundle["report"]["summary"], "meta": bundle["report"]["meta"]}


@app.post("/reload", dependencies=protected, tags=["model"])
def reload_model() -> dict:
    """Pick up a freshly trained model without restarting the server."""
    bundle = service.reload_bundle()
    return {"reloaded": True, "model": bundle["model_name"], "trained_at": bundle["report"]["meta"]["trained_at"]}


# --------------------------------------------------------------------------- #
# Operations
# --------------------------------------------------------------------------- #


@app.get("/history", dependencies=protected, tags=["operations"])
def history(limit: int = Query(default=500, ge=1, le=5000)) -> list[dict]:
    """Most recent predictions, newest first."""
    return storage.load_history(limit)


@app.get("/monitor", dependencies=protected, tags=["operations"])
def monitor() -> dict:
    """Heuristic input-drift check over the most recent 1,000 predictions."""
    return service.drift_report(storage.load_history(1000))
