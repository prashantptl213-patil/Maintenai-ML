/** Step 6 - evaluation: how the chosen model does on machines it has never seen. */
import { Bar, BarChart, CartesianGrid, LabelList, Line, LineChart, ReferenceLine, Tooltip, XAxis, YAxis } from "recharts";

import { Chart, TooltipBox, barCursor, tooltipFor } from "../../components/charts";
import { DataTable } from "../../components/DataTable";
import { Card, More, StatRow } from "../../components/ui";
import { compact, fixed, int, pct } from "../../lib/format";
import { axisProps, color, gridProps, modelColor, modelShortName, status } from "../../lib/theme";
import type { EvaluationStep as Step } from "../../lib/types";

export function EvaluationStep({ step }: { step: Step }) {
  const m = step.test_metrics;
  const cm = m.confusion_matrix;
  const ci = step.confidence_intervals;

  const importance = [...step.importance]
    .sort((a, b) => b.importance - a.importance)
    .slice(0, 6)
    .map((f) => ({ name: f.label.replace(/\s*-.*?\(/, " (").replace(/\s*\(.*\)/, ""), value: f.importance }));

  const cost = step.threshold_curve.threshold.map((t, i) => ({ t, cost: step.threshold_curve.cost[i] }));

  const curveKeys = Object.keys(step.curves);

  return (
    <>
      <StatRow
        items={[
          {
            label: "Failures caught",
            value: pct(m.recall),
            note: `${cm.tp} of ${cm.tp + cm.fn} · range ${pct(ci.recall.low)}–${pct(ci.recall.high)}`,
            tone: status.low.ink,
          },
          {
            label: "Alerts that were real",
            value: pct(m.precision),
            note: `about 1 in ${Math.round(1 / Math.max(m.precision, 0.01))} alerts is a true failure`,
          },
          {
            label: "Cost saved",
            value: pct(step.business.saving_share),
            note: `${compact(step.business.cost_with_model)} vs ${compact(step.business.cost_do_nothing)}`,
          },
        ]}
      />

      <Card
        title={`Results on ${int(cm.tp + cm.fn + cm.fp + cm.tn)} machines the model never saw`}
        subtitle={`An alert is raised when the risk is above ${pct(step.threshold, 1)}. That threshold was chosen to keep total cost lowest.`}
      >
        <div className="outcomes">
          <div className="outcome good">
            <strong>{int(cm.tp)}</strong>
            <span>failures caught in time</span>
          </div>
          <div className="outcome bad">
            <strong>{int(cm.fn)}</strong>
            <span>failures missed</span>
          </div>
          <div className="outcome warn">
            <strong>{int(cm.fp)}</strong>
            <span>false alarms (extra inspections)</span>
          </div>
          <div className="outcome neutral">
            <strong>{int(cm.tn)}</strong>
            <span>healthy machines left alone</span>
          </div>
        </div>
        <p className="footnote">
          A missed failure costs about 25× more than an extra inspection, so the model is tuned to rather raise one alert
          too many than miss a breakdown.
        </p>
      </Card>

      <Card title="What the model pays attention to" subtitle="How much the score drops when each input is scrambled. Longer bar = more important.">
        <Chart height={250}>
          <BarChart data={importance} layout="vertical" margin={{ left: 0, right: 48, top: 0, bottom: 0 }}>
            <XAxis type="number" hide domain={[0, "dataMax"]} />
            <YAxis type="category" dataKey="name" width={170} {...axisProps} axisLine={false} />
            <Tooltip cursor={barCursor} content={tooltipFor<(typeof importance)[number]>((d) => <TooltipBox title={d.name} rows={[["Score drop", fixed(d.value)]]} />)} />
            <Bar dataKey="value" fill={color.blue} radius={[0, 4, 4, 0]} barSize={18}>
              <LabelList dataKey="value" position="right" fill={color.ink} fontSize={12} fontWeight={600} formatter={(v) => fixed(Number(v), 2)} />
            </Bar>
          </BarChart>
        </Chart>
      </Card>

      <More label="More detail for data scientists">
        <div className="grid two">
          <div>
            <h4 className="sub-title">Choosing the alert threshold</h4>
            <p className="footnote">Expected cost on the validation data at each threshold (log scale).</p>
            <Chart height={240}>
              <LineChart data={cost} margin={{ left: 0, right: 12, top: 12, bottom: 0 }}>
                <CartesianGrid {...gridProps} />
                <XAxis
                  dataKey="t"
                  type="number"
                  scale="log"
                  domain={["dataMin", 1]}
                  ticks={[0.001, 0.01, 0.1, 1]}
                  tickFormatter={(v) => pct(v, v < 0.01 ? 1 : 0)}
                  {...axisProps}
                  axisLine={{ stroke: color.axis }}
                />
                <YAxis {...axisProps} axisLine={false} tickFormatter={compact} width={48} />
                <ReferenceLine x={step.threshold} stroke={color.aqua} strokeWidth={2} />
                <Tooltip
                  cursor={{ stroke: color.axis }}
                  content={tooltipFor<(typeof cost)[number]>((d) => (
                    <TooltipBox title={`Threshold ${pct(d.t, 1)}`} rows={[["Expected cost", int(d.cost)]]} />
                  ))}
                />
                <Line type="monotone" dataKey="cost" stroke={color.blue} strokeWidth={2} dot={false} isAnimationActive={false} />
              </LineChart>
            </Chart>
          </div>
          <div>
            <h4 className="sub-title">Precision-recall curves</h4>
            <p className="footnote">Closer to the top-right corner is better.</p>
            <Chart
              height={240}
              legend={curveKeys.map((k) => ({ label: modelShortName[k] ?? k, color: modelColor[k] ?? color.grey, line: true }))}
            >
              <LineChart margin={{ left: 0, right: 12, top: 8, bottom: 0 }}>
                <CartesianGrid {...gridProps} />
                <XAxis type="number" dataKey="x" domain={[0, 1]} ticks={[0, 0.5, 1]} {...axisProps} axisLine={{ stroke: color.axis }} />
                <YAxis type="number" domain={[0, 1]} ticks={[0, 0.5, 1]} {...axisProps} axisLine={false} width={32} />
                {curveKeys.map((k) => (
                  <Line
                    key={k}
                    data={step.curves[k].pr.recall.map((x, i) => ({ x, y: step.curves[k].pr.precision[i] }))}
                    dataKey="y"
                    stroke={modelColor[k] ?? color.grey}
                    strokeWidth={k === "random_forest" ? 2.5 : 1.5}
                    dot={false}
                    isAnimationActive={false}
                  />
                ))}
              </LineChart>
            </Chart>
          </div>
        </div>

        <div className="grid two">
          <div>
            <h4 className="sub-title">Fairness across product grades</h4>
            <DataTable
              rows={step.by_type}
              rowKey={(r) => r.group}
              columns={[
                { key: "group", header: "Grade", render: (r) => <strong>{r.group}</strong> },
                { key: "failures", header: "Failures", numeric: true },
                { key: "recall", header: "Caught", numeric: true, render: (r) => pct(r.recall) },
                { key: "precision", header: "Alerts real", numeric: true, render: (r) => pct(r.precision) },
              ]}
            />
          </div>
          <div>
            <h4 className="sub-title">Can it tell the failure type?</h4>
            <DataTable
              rows={step.failure_modes}
              rowKey={(r) => r.mode}
              columns={[
                { key: "name", header: "Failure type", render: (r) => <strong>{r.name}</strong> },
                { key: "pr", header: "Score", numeric: true, render: (r) => fixed(r.pr_auc ?? null, 2) },
                {
                  key: "status",
                  header: "Verdict",
                  render: (r) => <span className={`tag ${r.reliable ? "ok" : "muted"}`}>{r.reliable ? "Reliable" : "Unreliable"}</span>,
                },
              ]}
            />
          </div>
        </div>
        <p className="footnote">
          Score = PR-AUC {fixed(m.pr_auc)} (95% range {fixed(ci.pr_auc.low)}–{fixed(ci.pr_auc.high)}), ROC-AUC {fixed(m.roc_auc)},
          Brier {fixed(m.brier, 4)}. Ranges come from 500 bootstrap resamples of the test set.
        </p>
      </More>
    </>
  );
}
