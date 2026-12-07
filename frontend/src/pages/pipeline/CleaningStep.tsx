/** Step 2 - cleaning: every decision, and why outliers were kept. */
import { Check } from "lucide-react";

import { DataTable } from "../../components/DataTable";
import { Card, More, StatRow } from "../../components/ui";
import { int, pct } from "../../lib/format";
import type { CleaningStep as Step } from "../../lib/types";

export function CleaningStep({ step }: { step: Step }) {
  const audit = step.label_audit;
  const torque = step.outliers.find((o) => o.feature.startsWith("torque")) ?? step.outliers[0];

  return (
    <>
      <StatRow
        items={[
          { label: "Rows kept", value: int(step.rows_out), note: `of ${int(step.rows_in)}` },
          { label: "Rows removed", value: int(step.rows_removed), note: "no gaps or duplicates found" },
          {
            label: "Odd labels found",
            value: audit.failure_without_mode + audit.mode_without_failure,
            note: "documented, not changed",
          },
        ]}
      />

      <Card title="What was checked" subtitle="Each check runs every time, even when the data turns out to be clean.">
        <ul className="checklist">
          {step.actions.map((a) => (
            <li key={a.action}>
              <Check size={17} />
              <div>
                <strong>{a.action}</strong>
                <span>{a.decision}</span>
              </div>
              {a.rows_affected > 0 && <span className="tag warn">{int(a.rows_affected)} rows</span>}
            </li>
          ))}
        </ul>
      </Card>

      {torque && (
        <Card title="Why outliers were kept">
          <p className="lead">
            Extreme {torque.feature.split("_")[0]} readings fail <strong>{pct(torque.failure_rate_in_outliers)}</strong> of
            the time, compared with <strong>{pct(torque.failure_rate_overall, 1)}</strong> overall. They aren't noise - they
            are exactly the signal we want the model to learn.
          </p>
        </Card>
      )}

      <More label="Outlier details per sensor">
        <DataTable
          rows={step.outliers}
          rowKey={(r) => r.feature}
          columns={[
            { key: "feature", header: "Sensor", render: (r) => r.feature.replaceAll("_", " ") },
            { key: "outliers", header: "Outliers", numeric: true, render: (r) => int(r.outliers) },
            { key: "share", header: "Share", numeric: true, render: (r) => pct(r.share, 1) },
            { key: "fail", header: "Failure rate in outliers", numeric: true, render: (r) => pct(r.failure_rate_in_outliers, 1) },
          ]}
        />
      </More>
    </>
  );
}
