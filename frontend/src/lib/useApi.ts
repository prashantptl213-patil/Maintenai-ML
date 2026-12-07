/**
 * Small data-fetching hook: `{ data, error, loading, reload }`.
 *
 * The training report rarely changes, so it is cached at module level and
 * shared between pages - switching tabs is instant. Call `clearReportCache()`
 * after reloading the model.
 */
import { useCallback, useEffect, useState } from "react";

import { api } from "./api";
import type { TrainingReport } from "./types";

export interface AsyncState<T> {
  data: T | null;
  error: string | null;
  loading: boolean;
  reload: () => void;
}

export function useApi<T>(loader: () => Promise<T>, deps: unknown[] = []): AsyncState<T> {
  const [data, setData] = useState<T | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [loading, setLoading] = useState(true);
  const [tick, setTick] = useState(0);

  useEffect(() => {
    let cancelled = false;
    setLoading(true);
    loader()
      .then((value) => {
        if (!cancelled) {
          setData(value);
          setError(null);
        }
      })
      .catch((err: Error) => {
        if (!cancelled) setError(err.message);
      })
      .finally(() => {
        if (!cancelled) setLoading(false);
      });
    return () => {
      cancelled = true;
    };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [tick, ...deps]);

  const reload = useCallback(() => setTick((t) => t + 1), []);
  return { data, error, loading, reload };
}

let reportPromise: Promise<TrainingReport> | null = null;

export function clearReportCache(): void {
  reportPromise = null;
}

function loadReport(): Promise<TrainingReport> {
  if (!reportPromise) {
    reportPromise = api.report().catch((err) => {
      reportPromise = null; // don't cache failures
      throw err;
    });
  }
  return reportPromise;
}

export function useReport(): AsyncState<TrainingReport> {
  return useApi(loadReport);
}
