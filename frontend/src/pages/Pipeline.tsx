/**
 * How it was built - a guided walk through the six pipeline steps.
 *
 * Every step follows the same calm rhythm:
 *   why it matters -> 3 key numbers -> one main picture -> what we learned,
 * with the method and the detailed tables folded away under "Show more".
 * The active step lives in the URL (/pipeline/3), so it can be linked to.
 */
import { ArrowLeft, ArrowRight } from "lucide-react";
import { Link, useParams } from "react-router-dom";

import { ApiUnavailable, Card, KeyPoints, Loading, More, PageHeader } from "../components/ui";
import { useReport } from "../lib/useApi";
import { CleaningStep } from "./pipeline/CleaningStep";
import { CollectionStep } from "./pipeline/CollectionStep";
import { EdaStep } from "./pipeline/EdaStep";
import { EvaluationStep } from "./pipeline/EvaluationStep";
import { FeatureStep } from "./pipeline/FeatureStep";
import { ModelStep } from "./pipeline/ModelStep";

/** Short names for the stepper - the full titles come from the report. */
const SHORT = ["Collect", "Clean", "Explore", "Features", "Models", "Evaluate"];

/** Where each step lives in the code base. */
const MODULE = [
  "src/data/ingestion.py",
  "src/data/cleaning.py",
  "src/data/eda.py",
  "src/features/engineering.py",
  "src/models/training.py",
  "src/models/evaluation.py",
];

export function PipelinePage() {
  const { data: report, error, loading } = useReport();
  const params = useParams();
  const active = Math.min(6, Math.max(1, Number(params.step ?? 1) || 1));

  if (loading) return <Loading />;
  if (error || !report) return <ApiUnavailable error={error ?? "No report available."} />;

  const [s1, s2, s3, s4, s5, s6] = report.steps;
  const step = report.steps[active - 1];

  return (
    <>
      <PageHeader title="How the model was built">
        Six steps from a raw CSV file to a tested model. Every number here comes straight from the training run.
      </PageHeader>

      <nav className="stepper" aria-label="Pipeline steps">
        {report.steps.map((s, i) => (
          <Link
            key={s.step}
            to={`/pipeline/${s.step}`}
            className={`stepper-item ${s.step === active ? "active" : ""} ${s.step < active ? "done" : ""}`}
            aria-current={s.step === active ? "step" : undefined}
          >
            <span className="stepper-num">{s.step}</span>
            <span className="stepper-label">{SHORT[i]}</span>
          </Link>
        ))}
      </nav>

      <div key={active} className="step-panel">
        <Card>
          <div className="step-intro">
            <span className="eyebrow">
              Step {active} of 6 · <code>{MODULE[active - 1]}</code>
            </span>
            <h2>{step.title}</h2>
            <p>{step.why.replace(/\*(.+?)\*/g, "$1")}</p>
          </div>
        </Card>

        {active === 1 && <CollectionStep step={s1} />}
        {active === 2 && <CleaningStep step={s2} />}
        {active === 3 && <EdaStep step={s3} />}
        {active === 4 && <FeatureStep step={s4} />}
        {active === 5 && <ModelStep step={s5} />}
        {active === 6 && <EvaluationStep step={s6} />}

        <Card title="What we learned">
          <KeyPoints items={step.findings} />
        </Card>

        <More label="How this step was done">
          <ol className="how-list">
            {step.how.map((h) => (
              <li key={h}>{h}</li>
            ))}
          </ol>
        </More>

        <div className="step-nav">
          {active > 1 ? (
            <Link className="btn ghost" to={`/pipeline/${active - 1}`}>
              <ArrowLeft size={16} /> {report.steps[active - 2].title}
            </Link>
          ) : (
            <span />
          )}
          {active < 6 && (
            <Link className="btn primary" to={`/pipeline/${active + 1}`}>
              Next: {report.steps[active].title} <ArrowRight size={16} />
            </Link>
          )}
        </div>
      </div>
    </>
  );
}
