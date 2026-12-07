/** Step 5 - model building: four model families compared on equal terms. */
import { Trophy } from "lucide-react";
import { Bar, BarChart, CartesianGrid, LabelList, Tooltip, XAxis, YAxis } from "recharts";

import { Chart, TooltipBox, barCursor, tooltipFor } from "../../components/charts";
import { DataTable } from "../../components/DataTable";
import { Card, More } from "../../components/ui";
import { compact, fixed, pct } from "../../lib/format";
import { axisProps, color, gridProps, modelColor, modelShortName } from "../../lib/theme";
import type { ModelStep as Step } from "../../lib/types";

export function ModelStep({ step }: { step: Step }) {
  const models = step.candidates.filter((c) => !c.is_baseline);

  const ablation = models
    .filter((c) => c.raw_features_cv_pr_auc !== null)
    .map((c) => ({
      name: modelShortName[c.key] ?? c.name,
      raw: c.raw_features_cv_pr_auc ?? 0,
      engineered: c.cv_pr_auc_mean,
    }));

  return (
    <>
      <div className="grid four">
        {models.map((c) => (
          <div className={`card model ${c.selected ? "winner" : ""}`} key={c.key} style={{ borderTopColor: modelColor[c.key] }}>
            <span className="eyebrow">{c.family}</span>
            <h3>
              {modelShortName[c.key] ?? c.name}
              {c.selected && (
                <span className="tag ok">
                  <Trophy size={12} /> Chosen
                </span>
              )}
            </h3>
            <div className="model-score">
              {fixed(c.cv_pr_auc_mean, 2)}
              <span>score</span>
            </div>
            <p>{c.why}</p>
          </div>
        ))}
      </div>

      <Card
        title="Did the new features help?"
        subtitle="Score of each model with only the original sensors, and with the three new physics features added."
      >
        <Chart
          height={280}
          legend={[
            { label: "Original sensors only", color: color.grey },
            { label: "With new features", color: color.blue },
          ]}
        >
          <BarChart data={ablation} margin={{ left: 0, right: 0, top: 20, bottom: 0 }} barGap={4}>
            <CartesianGrid {...gridProps} />
            <XAxis dataKey="name" {...axisProps} axisLine={{ stroke: color.axis }} />
            <YAxis domain={[0, 1]} {...axisProps} axisLine={false} width={36} />
            <Tooltip
              cursor={barCursor}
              content={tooltipFor<(typeof ablation)[number]>((d) => (
                <TooltipBox
                  title={d.name}
                  rows={[
                    ["Original only", fixed(d.raw)],
                    ["With new features", fixed(d.engineered)],
                    ["Gain", `${d.engineered >= d.raw ? "+" : ""}${fixed(d.engineered - d.raw)}`],
                  ]}
                />
              ))}
            />
            <Bar dataKey="raw" fill={color.grey} radius={[4, 4, 0, 0]} barSize={28}>
              <LabelList dataKey="raw" position="top" fill={color.inkMuted} fontSize={11} formatter={(v) => fixed(Number(v), 2)} />
            </Bar>
            <Bar dataKey="engineered" fill={color.blue} radius={[4, 4, 0, 0]} barSize={28}>
              <LabelList dataKey="engineered" position="top" fill={color.ink} fontSize={11} fontWeight={600} formatter={(v) => fixed(Number(v), 2)} />
            </Bar>
          </BarChart>
        </Chart>
      </Card>

      <Card title="Why this model?">
        <p className="lead">{step.selection_reason}</p>
        <p className="footnote">
          The choice uses cross-validation on the training data only. The test data plays no part, so the final test
          stays honest.
        </p>
      </Card>

      <More label="Full comparison table">
        <DataTable
          rows={step.candidates}
          rowKey={(r) => r.key}
          highlight={(r) => r.selected}
          columns={[
            { key: "name", header: "Model", render: (r) => <strong>{r.name}</strong> },
            { key: "cv", header: "CV score", numeric: true, render: (r) => `${fixed(r.cv_pr_auc_mean)} ± ${fixed(r.cv_pr_auc_std)}` },
            { key: "test", header: "Test score", numeric: true, render: (r) => fixed(r.test.pr_auc) },
            { key: "recall", header: "Failures caught", numeric: true, render: (r) => pct(r.test.recall) },
            { key: "precision", header: "Alerts correct", numeric: true, render: (r) => pct(r.test.precision) },
            { key: "cost", header: "Cost", numeric: true, render: (r) => compact(r.test.expected_cost) },
            { key: "time", header: "Tuning time", numeric: true, render: (r) => `${Math.round(r.tuning_seconds)}s` },
          ]}
        />
        <p className="footnote">Score = PR-AUC (average precision). 1.0 is perfect; guessing scores about 0.03.</p>
      </More>
    </>
  );
}
