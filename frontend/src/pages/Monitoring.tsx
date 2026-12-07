/** History - what has the model been asked, and do new readings still look like the training data? */
import { CheckCircle2, Download, RefreshCw, TriangleAlert } from "lucide-react";
import Papa from "papaparse";
import { CartesianGrid, Scatter, ScatterChart, Tooltip, XAxis, YAxis } from "recharts";

import { Chart, TooltipBox, tooltipFor } from "../components/charts";
import { DataTable } from "../components/DataTable";
import { ApiUnavailable, Card, Loading, More, Notice, PageHeader, RiskBadge, StatRow } from "../components/ui";
import { api } from "../lib/api";
import { int, pct } from "../lib/format";
import { RISK_ORDER, axisProps, gridProps, status } from "../lib/theme";
import type { HistoryRow, RiskLevel } from "../lib/types";
import { useApi } from "../lib/useApi";

// Marker shape per risk level - a second cue besides colour.
const SHAPES: Record<RiskLevel, "circle" | "triangle" | "diamond" | "square"> = {
  low: "circle",
  elevated: "triangle",
  high: "diamond",
  critical: "square",
};

function exportLog(rows: HistoryRow[]) {
  const csv = Papa.unparse(
    rows.map(({ timestamp, type, air, process, rpm, torque, wear, probability, risk_level, alert }) => ({
      timestamp, type, air, process, rpm, torque, wear, probability, risk_level, alert,
    })),
  );
  const url = URL.createObjectURL(new Blob([csv], { type: "text/csv" }));
  Object.assign(document.createElement("a"), { href: url, download: "maintenai_history.csv" }).click();
  URL.revokeObjectURL(url);
}

export function MonitoringPage() {
  const history = useApi(() => api.history(1000));
  const drift = useApi(api.monitor);

  const header = (
    <PageHeader
      title="History"
      actions={
        <button
          className="btn"
          onClick={() => {
            history.reload();
            drift.reload();
          }}
        >
          <RefreshCw size={15} /> Refresh
        </button>
      }
    >
      Every check is saved here. We also watch whether new readings still look like the data the model learned from.
    </PageHeader>
  );

  if (history.loading && !history.data) return <>{header}<Loading /></>;
  if (history.error) return <>{header}<ApiUnavailable error={history.error} /></>;

  const rows = [...(history.data ?? [])].reverse(); // oldest first
  if (!rows.length) {
    return (
      <>
        {header}
        <Notice>Nothing here yet - check a machine or a fleet and the results will appear.</Notice>
      </>
    );
  }

  const points = rows.map((r, i) => ({ index: i + 1, probability: r.probability, level: r.risk_level, time: r.timestamp }));
  const alerts = rows.filter((r) => r.alert).length;
  const last = new Date(rows[rows.length - 1].timestamp);
  const report = drift.data;
  const shifted = report?.features.filter((f) => f.flag) ?? [];
  const enoughData = Boolean(report && report.features.length);

  return (
    <>
      {header}

      <StatRow
        items={[
          { label: "Machines checked", value: int(rows.length) },
          { label: "Flagged for inspection", value: pct(alerts / rows.length), note: `${int(alerts)} checks` },
          {
            label: "Last check",
            value: last.toLocaleTimeString([], { hour: "2-digit", minute: "2-digit" }),
            note: last.toLocaleDateString([], { day: "numeric", month: "short", year: "numeric" }),
          },
          {
            label: "Input readings",
            value: !enoughData ? "–" : shifted.length ? "Shifted" : "Normal",
            note: !enoughData ? "need more checks" : shifted.length ? `${shifted.length} sensor${shifted.length === 1 ? " looks" : "s look"} different` : "match the training data",
            tone: !enoughData ? undefined : shifted.length ? status.high.ink : status.low.ink,
          },
        ]}
      />

      <Card title="Risk of every check" subtitle="Oldest on the left, newest on the right.">
        <Chart
          height={260}
          legend={RISK_ORDER.map((l) => ({ label: `${status[l].icon} ${status[l].label}`, color: status[l].color }))}
        >
          <ScatterChart margin={{ left: 0, right: 12, top: 8, bottom: 0 }}>
            <CartesianGrid {...gridProps} />
            <XAxis type="number" dataKey="index" domain={[1, "dataMax"]} {...axisProps} axisLine={{ stroke: "#c9ced6" }} />
            <YAxis
              type="number"
              dataKey="probability"
              domain={[0, 1]}
              ticks={[0, 0.25, 0.5, 0.75, 1]}
              tickFormatter={(v) => pct(v)}
              {...axisProps}
              axisLine={false}
              width={44}
            />
            <Tooltip
              cursor={false}
              content={tooltipFor<(typeof points)[number]>((d) => (
                <TooltipBox
                  title={`Check #${d.index}`}
                  rows={[
                    ["Chance of failure", pct(d.probability, 1)],
                    ["Risk", status[d.level].label],
                    ["Time", new Date(d.time).toLocaleString()],
                  ]}
                />
              ))}
            />
            {RISK_ORDER.map((level) => (
              <Scatter
                key={level}
                data={points.filter((p) => p.level === level)}
                fill={status[level].color}
                shape={SHAPES[level]}
                isAnimationActive={false}
              />
            ))}
          </ScatterChart>
        </Chart>
      </Card>

      <Card
        title="Do new readings still look normal?"
        subtitle="If the machines start running in conditions the model never saw, its answers become less reliable."
      >
        {drift.error && <Notice kind="error">{drift.error}</Notice>}
        {report && !enoughData && (
          <Notice>
            Needs at least {report.minimum_samples} checks to compare - {report.sample_count} so far.
          </Notice>
        )}
        {report && enoughData && (
          <ul className="drift-list">
            {report.features.map((f) => (
              <li key={f.feature}>
                {f.flag ? (
                  <TriangleAlert size={18} color={status.high.color} />
                ) : (
                  <CheckCircle2 size={18} color={status.low.color} />
                )}
                <strong>{f.label}</strong>
                <span className="muted">
                  recent avg {f.recent_mean.toFixed(1)} · normal {f.training_mean.toFixed(1)} · {pct(f.share_out_of_range)} outside
                  normal range
                </span>
                <span className={`tag ${f.flag ? "warn" : "ok"}`}>{f.flag ? "Shifted" : "Normal"}</span>
              </li>
            ))}
          </ul>
        )}
      </Card>

      <More label={`Full log (${int(rows.length)} checks)`}>
        <div className="more-actions">
          <button className="btn small" onClick={() => exportLog(rows)}>
            <Download size={14} /> Export CSV
          </button>
        </div>
        <DataTable
          rows={[...rows].reverse()}
          maxHeight
          columns={[
            { key: "timestamp", header: "Time", render: (r) => new Date(r.timestamp).toLocaleString() },
            { key: "risk", header: "Risk", render: (r) => <RiskBadge level={r.risk_level} /> },
            { key: "probability", header: "Chance", numeric: true, render: (r) => pct(r.probability, 1) },
            { key: "type", header: "Type" },
            { key: "rpm", header: "rpm", numeric: true, render: (r) => int(r.rpm) },
            { key: "torque", header: "Torque", numeric: true },
            { key: "wear", header: "Wear", numeric: true },
          ]}
        />
      </More>
    </>
  );
}
