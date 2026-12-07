/** Route table. Each page lives in src/pages/. */
import { Navigate, Route, Routes } from "react-router-dom";

import { Layout } from "./components/Layout";
import { BatchPage } from "./pages/Batch";
import { MonitoringPage } from "./pages/Monitoring";
import { OverviewPage } from "./pages/Overview";
import { PipelinePage } from "./pages/Pipeline";
import { PredictPage } from "./pages/Predict";

export function App() {
  return (
    <Routes>
      <Route element={<Layout />}>
        <Route index element={<OverviewPage />} />
        <Route path="pipeline" element={<PipelinePage />} />
        <Route path="pipeline/:step" element={<PipelinePage />} />
        <Route path="predict" element={<PredictPage />} />
        <Route path="batch" element={<BatchPage />} />
        <Route path="monitoring" element={<MonitoringPage />} />
        <Route path="*" element={<Navigate to="/" replace />} />
      </Route>
    </Routes>
  );
}
