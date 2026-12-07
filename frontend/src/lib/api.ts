/**
 * Typed client for the model API.
 *
 * All calls go to /api/*, which the dev server (vite.config.ts) or the
 * production server (server/index.mjs) forwards to FastAPI with the API key
 * attached. Errors are normalised into readable `ApiError` messages.
 */
import type { DriftReport, HistoryRow, Prediction, Reading, ReadyInfo, TrainingReport } from "./types";

export class ApiError extends Error {
  constructor(
    message: string,
    readonly status: number,
  ) {
    super(message);
  }
}

function explain(status: number, detail: unknown): string {
  if (status === 401) {
    return "The API rejected the request (401). Start the dashboard server with the same API_KEY as the API.";
  }
  if (status === 502 || status === 504) {
    return typeof detail === "string" ? detail : "Cannot reach the model API. Is `uvicorn src.api.app:app` running?";
  }
  if (status === 503) {
    return typeof detail === "string" ? detail : "No trained model yet - run `python -m src.pipeline`.";
  }
  if (Array.isArray(detail)) {
    // FastAPI / pydantic validation errors: [{loc: [...], msg: "..."}]
    return detail
      .map((d: { loc?: unknown[]; msg?: string }) => `${(d.loc ?? []).slice(1).join(".")}: ${d.msg}`)
      .join("; ");
  }
  return typeof detail === "string" ? detail : `Request failed with status ${status}`;
}

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  let response: Response;
  try {
    response = await fetch(`/api${path}`, {
      ...init,
      headers: { "Content-Type": "application/json", ...init?.headers },
    });
  } catch {
    throw new ApiError("Cannot reach the dashboard server.", 0);
  }

  const body = await response.json().catch(() => null);
  if (!response.ok) {
    throw new ApiError(explain(response.status, body?.detail), response.status);
  }
  return body as T;
}

const post = <T>(path: string, payload: unknown) =>
  request<T>(path, { method: "POST", body: JSON.stringify(payload) });

export const api = {
  ready: () => request<ReadyInfo>("/ready"),
  report: () => request<TrainingReport>("/report"),
  history: (limit = 1000) => request<HistoryRow[]>(`/history?limit=${limit}`),
  monitor: () => request<DriftReport>("/monitor"),
  predict: (reading: Reading) => post<Prediction>("/predict", reading),
  batch: (readings: Reading[]) => post<Prediction[]>("/batch", { readings }),
  reload: () => post<ReadyInfo & { reloaded: boolean }>("/reload", {}),
};
