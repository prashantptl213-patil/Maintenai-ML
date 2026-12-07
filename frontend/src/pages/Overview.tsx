/** Overview - the three numbers that matter, the winning model and what it saves. */
import { ArrowRight, Gauge, ListChecks } from "lucide-react";
import { Link } from "react-router-dom";
import { Bar, BarChart, Cell, LabelList, Tooltip, XAxis, YAxis } from "recharts";

import { Chart, TooltipBox, barCursor, tooltipFor } from "../components/charts";
import { ApiUnavailable, Card, Loading, PageHeader, StatRow } from "../components/ui";
import { compact, fixed, int, pct } from "../lib/format";
import { axisProps, color, modelColor, modelShortName, status } from "../lib/theme";
import { useReport } from "../lib/useApi";

const STEP_BLURB = [
  "Load & verify the data",
  "Clean & check quality",
  "Explore the patterns",
  "Add physics features",
  "Train & compare 4 models",
  "Test on unseen machines",
];

export function OverviewPage() {
  const { data: report, error, loading } = useReport();
  if (loading) return <Loading />;
  if (error || !report) return <ApiUnavailable error={error ?? "No report available."} />;

  const { summary } = report;
  const s5 = report.steps[4];
  const s6 = report.steps[5];
  const test = summary.test;
  const business = s6.business;

  // Winner in its own colour, everyone else grey: the story is "which one won".
  const leaderboard = s5.candidates
    .filter((c) => !c.is_baseline)
    .sort((a, b) => b.cv_pr_auc_mean - a.cv_pr_auc_mean)
    .map((c) => ({
      name: modelShortName[c.key] ?? c.name,
      value: c.cv_pr_auc_mean,
      fill: c.selected ? modelColor[c.key] : color.grey,
      selected: c.selected,
    }));

  const costs = [
    { name: "Fix after it breaks", value: business.cost_do_nothing, fill: color.grey },
    { name: "Inspect everything", value: business.cost_inspect_everything, fill: color.grey },
    { name: "With MaintenAI", value: business.cost_with_model, fill: color.aqua },
  ];

  return (
    <>
      <PageHeader
        title="Predict machine failures before they happen"
        actions={
          <>
            <Link to="/predict" className="btn primary">
              <Gauge size={16} /> Check a machine
            </Link>
            <Link to="/batch" className="btn">
              <ListChecks size={16} /> Check a fleet
            </Link>
          </>
        }
      >
        A {summary.selected_model} model, trained on {int(summary.records)} sensor readings, warns you when a machine
        is likely to fail so you can fix it first.
      </PageHeader>

      <StatRow
        items={[
          {
            label: "Failures caught",
            value: pct(test.recall),
            note: `${test.confusion_matrix.tp} of ${business.test_failures} failures on machines it never saw`,
            tone: status.low.ink,
          },
          {
            label: "Maintenance cost saved",
            value: pct(business.saving_share),
            note: "compared with fixing machines after they break",
          },
          {
            label: "False alarms",
            value: int(test.confusion_matrix.fp),
            note: `out of ${int(business.test_healthy)} healthy machines (${pct(test.confusion_matrix.fp / business.test_healthy, 1)})`,
          },
        ]}
      />

      <div className="grid two">
        <Card title="Four models were compared" subtitle={`${summary.selected_model} scored highest. Score = PR-AUC, 1.0 is perfect.`}>
          <Chart height={220}>
            <BarChart data={leaderboard} layout="vertical" margin={{ left: 0, right: 44, top: 0, bottom: 0 }}>
              <XAxis type="number" domain={[0, 1]} hide />
              <YAxis type="category" dataKey="name" width={140} {...axisProps} axisLine={false} />
              <Tooltip
                cursor={barCursor}
                content={tooltipFor<(typeof leaderboard)[number]>((d) => (
                  <TooltipBox title={d.name} rows={[["Score (PR-AUC)", fixed(d.value)]]} />
                ))}
              />
              <Bar dataKey="value" radius={[0, 4, 4, 0]} barSize={18}>
                {leaderboard.map((d) => (
                  <Cell key={d.name} fill={d.fill} />
                ))}
                <LabelList dataKey="value" position="right" fill={color.ink} fontSize={12} fontWeight={600} formatter={(v) => fixed(Number(v), 2)} />
              </Bar>
            </BarChart>
          </Chart>
        </Card>

        <Card title="What it saves" subtitle={`Expected cost on ${int(business.test_failures + business.test_healthy)} test machines.`}>
          <Chart height={220}>
            <BarChart data={costs} margin={{ left: 0, right: 0, top: 22, bottom: 0 }}>
              <XAxis dataKey="name" {...axisProps} axisLine={{ stroke: color.axis }} />
              <YAxis hide />
              <Tooltip
                cursor={barCursor}
                content={tooltipFor<(typeof costs)[number]>((d) => <TooltipBox title={d.name} rows={[["Cost", int(d.value)]]} />)}
              />
              <Bar dataKey="value" radius={[4, 4, 0, 0]} barSize={56}>
                {costs.map((d) => (
                  <Cell key={d.name} fill={d.fill} />
                ))}
                <LabelList dataKey="value" position="top" fill={color.ink} fontSize={12} fontWeight={600} formatter={(v) => compact(Number(v))} />
              </Bar>
            </BarChart>
          </Chart>
          <p className="footnote">
            Assumes a missed failure costs {int(report.meta.costs.false_negative)} and a false alarm{" "}
            {int(report.meta.costs.false_positive)}.
          </p>
        </Card>
      </div>

      <Card
        title="How the model was built"
        subtitle="Six steps, each with its own code module and report."
        action={
          <Link to="/pipeline" className="link">
            See every step <ArrowRight size={15} />
          </Link>
        }
      >
        <div className="steps">
          {report.steps.map((step, i) => (
            <Link to={`/pipeline/${step.step}`} className="step" key={step.step}>
              <span className="step-num">{step.step}</span>
              <strong>{step.title}</strong>
              <span>{STEP_BLURB[i]}</span>
            </Link>
          ))}
        </div>
      </Card>
    </>
  );
}
