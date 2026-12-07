/** Step 4 - feature engineering: three physics features and whether they help. */
import { Bar, BarChart, Cell, Tooltip, XAxis, YAxis } from "recharts";

import { Chart, TooltipBox, barCursor, tooltipFor } from "../../components/charts";
import { DataTable } from "../../components/DataTable";
import { Card, More } from "../../components/ui";
import { int, pct } from "../../lib/format";
import { axisProps, color } from "../../lib/theme";
import type { FeatureStep as Step } from "../../lib/types";

export function FeatureStep({ step }: { step: Step }) {
  // Emphasis: new features in colour, the original sensors in grey.
  const scores = [...step.feature_scores]
    .sort((a, b) => b.mutual_information - a.mutual_information)
    .map((f) => ({ name: f.label, value: f.mutual_information, kind: f.kind }));

  const splits = (["train", "validation", "test"] as const).map((name) => ({ name, ...step.split[name] }));

  return (
    <>
      <div className="grid three">
        {step.engineered.map((f) => (
          <div className="card feature" key={f.feature}>
            <span className="eyebrow">Catches {f.mechanism.toLowerCase()}</span>
            <h3>{f.label}</h3>
            <code className="formula">{f.formula}</code>
            <p>{f.why}</p>
          </div>
        ))}
      </div>

      <Card
        title="Are the new features useful?"
        subtitle="How much each input tells us about failure (mutual information, higher = more useful)."
      >
        <Chart
          height={300}
          legend={[
            { label: "New feature", color: color.orange },
            { label: "Original sensor", color: color.grey },
          ]}
        >
          <BarChart data={scores} layout="vertical" margin={{ left: 0, right: 16, top: 0, bottom: 0 }}>
            <XAxis type="number" hide />
            <YAxis type="category" dataKey="name" width={210} {...axisProps} axisLine={false} />
            <Tooltip
              cursor={barCursor}
              content={tooltipFor<(typeof scores)[number]>((d) => (
                <TooltipBox title={d.name} rows={[["Usefulness", d.value.toFixed(4)], ["Kind", d.kind === "raw" ? "Original sensor" : "New feature"]]} />
              ))}
            />
            <Bar dataKey="value" radius={[0, 4, 4, 0]} barSize={16}>
              {scores.map((s) => (
                <Cell key={s.name} fill={s.kind === "engineered" ? color.orange : color.grey} />
              ))}
            </Bar>
          </BarChart>
        </Chart>
      </Card>

      <More label="How the data was split for training and testing">
        <DataTable
          rows={splits}
          rowKey={(r) => r.name}
          columns={[
            { key: "name", header: "Split", render: (r) => <strong style={{ textTransform: "capitalize" }}>{r.name}</strong> },
            { key: "rows", header: "Readings", numeric: true, render: (r) => int(r.rows) },
            { key: "failures", header: "Failures", numeric: true, render: (r) => int(r.failures) },
            { key: "rate", header: "Failure rate", numeric: true, render: (r) => pct(r.failure_rate, 1) },
          ]}
        />
        <p className="footnote">
          Stratified 60 / 20 / 20, so each part keeps the same failure rate. The test part is used only once, at the
          very end.
        </p>
      </More>
    </>
  );
}
