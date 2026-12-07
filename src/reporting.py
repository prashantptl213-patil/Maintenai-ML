"""
Report writer.

Produces two things in reports/:

    01_data_collection.json ... 06_evaluation.json   machine-readable, one per step
    pipeline_report.json                             all steps together (used by the API)
    REPORT.md                                        a readable write-up for humans

REPORT.md is regenerated on every training run, so the numbers in it are
always the real numbers - nothing is typed in by hand.
"""

from __future__ import annotations

import json
import math
from pathlib import Path

import numpy as np

STEP_FILES = {
    1: "01_data_collection.json",
    2: "02_cleaning.json",
    3: "03_eda.json",
    4: "04_feature_engineering.json",
    5: "05_model_building.json",
    6: "06_evaluation.json",
}


def _json_safe(value):
    """Convert numpy scalars and NaN into plain JSON values."""
    if isinstance(value, dict):
        return {str(k): _json_safe(v) for k, v in value.items()}
    if isinstance(value, list | tuple):
        return [_json_safe(v) for v in value]
    if isinstance(value, np.generic):
        value = value.item()
    if isinstance(value, float) and not math.isfinite(value):
        return None
    return value


def write_reports(report: dict, folder: Path) -> None:
    folder.mkdir(parents=True, exist_ok=True)
    safe = _json_safe(report)

    for step in safe["steps"]:
        (folder / STEP_FILES[step["step"]]).write_text(json.dumps(step, indent=2), encoding="utf-8")
    (folder / "pipeline_report.json").write_text(json.dumps(safe, indent=2), encoding="utf-8")
    (folder / "REPORT.md").write_text(render_markdown(safe), encoding="utf-8")


# --------------------------------------------------------------------------- #
# Markdown rendering
# --------------------------------------------------------------------------- #


def _table(headers: list[str], rows: list[list]) -> str:
    lines = ["| " + " | ".join(headers) + " |", "|" + "|".join("---" for _ in headers) + "|"]
    lines += ["| " + " | ".join(str(cell) for cell in row) + " |" for row in rows]
    return "\n".join(lines)


def _section(step: dict) -> list[str]:
    out = [f"## Step {step['step']} - {step['title']}", "", f"**Why.** {step['why']}", "", "**How.**", ""]
    out += [f"{i}. {item}" for i, item in enumerate(step["how"], 1)]
    out += ["", "**Results.**", ""]
    out += [f"- {finding}" for finding in step["findings"]]
    out.append("")
    return out


def _fmt(value, digits: int = 3) -> str:
    return "-" if value is None else f"{value:.{digits}f}"


def render_markdown(report: dict) -> str:
    meta, summary = report["meta"], report["summary"]
    s1, s2, s3, s4, s5, s6 = report["steps"]
    test = summary["test"]

    md = [
        "# MaintenAI - Training Report",
        "",
        f"_Generated automatically on {meta['trained_at']} by `python -m src.pipeline` "
        f"(v{meta['version']}, scikit-learn {meta['scikit_learn']}, {meta['runtime_seconds']}s)._",
        "",
        "## Headline",
        "",
        _table(
            ["Selected model", "Threshold", "Test PR-AUC", "Test ROC-AUC", "Recall", "Precision", "Brier"],
            [[
                summary["selected_model"],
                f"{summary['threshold']:.3f}",
                _fmt(test["pr_auc"]),
                _fmt(test["roc_auc"]),
                f"{test['recall']:.1%}",
                f"{test['precision']:.1%}",
                _fmt(test["brier"], 4),
            ]],
        ),
        "",
    ]

    # Step 1
    md += _section(s1)
    md += [
        _table(
            ["Column", "Role", "Type", "Unique", "Description"],
            [[d["column"], d["role"], d["dtype"], d["unique_values"], d["description"]] for d in s1["data_dictionary"]],
        ),
        "",
        f"Source: [{s1['source']['name']}]({s1['source']['url']}) - {s1['source']['licence']}. "
        f"SHA-256 `{s1['file']['sha256'][:16]}...`",
        "",
    ]

    # Step 2
    md += _section(s2)
    md += [
        _table(["Action", "Rows affected", "Decision"], [[a["action"], a["rows_affected"], a["decision"]] for a in s2["actions"]]),
        "",
        "Outlier audit (IQR rule, outliers kept):",
        "",
        _table(
            ["Feature", "Outliers", "Failure rate in outliers", "Overall"],
            [[o["feature"], o["outliers"], f"{o['failure_rate_in_outliers']:.1%}", f"{o['failure_rate_overall']:.1%}"] for o in s2["outliers"]],
        ),
        "",
    ]

    # Step 3
    md += _section(s3)
    md += [
        _table(
            ["Feature", "Mean (healthy)", "Mean (failure)", "Effect size"],
            [[f["label"], f"{f['mean_normal']:.2f}", f"{f['mean_failure']:.2f}", f"{f['effect_size']:+.2f}"] for f in s3["feature_stats"]],
        ),
        "",
    ]

    # Step 4
    md += _section(s4)
    md += [
        _table(["Feature", "Formula", "Targets", "Why"], [[e["label"], f"`{e['formula']}`", e["mechanism"], e["why"]] for e in s4["engineered"]]),
        "",
        _table(
            ["Feature", "Kind", "Mutual information", "abs(correlation)"],
            [[f["label"], f["kind"], f"{f['mutual_information']:.4f}", f"{f['abs_correlation']:.3f}"] for f in s4["feature_scores"]],
        ),
        "",
        _table(
            ["Split", "Rows", "Failures", "Failure rate"],
            [[k, v["rows"], v["failures"], f"{v['failure_rate']:.2%}"] for k, v in s4["split"].items()],
        ),
        "",
    ]

    # Step 5
    md += _section(s5)
    md += [
        _table(
            ["Model", "Family", "CV PR-AUC", "Raw-only CV", "FE gain", "Test PR-AUC", "Test recall", "Best params"],
            [
                [
                    ("**" + c["name"] + "**") if c["selected"] else c["name"],
                    c["family"],
                    f"{c['cv_pr_auc_mean']:.3f} +/- {c['cv_pr_auc_std']:.3f}",
                    _fmt(c["raw_features_cv_pr_auc"]),
                    "-" if c["feature_engineering_gain"] is None else f"{c['feature_engineering_gain']:+.3f}",
                    _fmt(c["test"]["pr_auc"]),
                    f"{c['test']['recall']:.1%}",
                    ", ".join(f"{k}={v}" for k, v in c["best_params"].items()) or "-",
                ]
                for c in s5["candidates"]
            ],
        ),
        "",
        f"**Selection.** {s5['selection_reason']}",
        "",
        "Why each model was tried:",
        "",
    ]
    md += [f"- **{c['name']}** - {c['why']}" for c in s5["candidates"]]
    md.append("")

    # Step 6
    md += _section(s6)
    cm, ci, biz = s6["test_metrics"]["confusion_matrix"], s6["confidence_intervals"], s6["business"]
    md += [
        "Confusion matrix (test):",
        "",
        _table(["", "Predicted healthy", "Predicted failure"], [["Actual healthy", cm["tn"], cm["fp"]], ["Actual failure", cm["fn"], cm["tp"]]]),
        "",
        "95% bootstrap confidence intervals:",
        "",
        _table(["Metric", "Low", "High"], [[k, f"{v['low']:.3f}", f"{v['high']:.3f}"] for k, v in ci.items()]),
        "",
        "Business view (test split):",
        "",
        _table(
            ["Strategy", "Expected cost"],
            [
                ["Do nothing (run to failure)", f"{biz['cost_do_nothing']:,.0f}"],
                ["Inspect every machine", f"{biz['cost_inspect_everything']:,.0f}"],
                [f"MaintenAI ({s6['model']})", f"**{biz['cost_with_model']:,.0f}**"],
            ],
        ),
        "",
        "Permutation importance (PR-AUC drop):",
        "",
        _table(["Feature", "Importance", "Std"], [[f["label"], f"{f['importance']:.4f}", f"{f['std']:.4f}"] for f in s6["importance"]]),
        "",
        "Failure-mode diagnostic models:",
        "",
        _table(
            ["Mode", "Name", "Train examples", "Test PR-AUC", "Status"],
            [[m["mode"], m["name"], m["train_positives"], _fmt(m.get("pr_auc")), m["status"]] for m in s6["failure_modes"]],
        ),
        "",
        "## Limitations",
        "",
        "- AI4I is synthetic; real plants need validation on their own data before any decision relies on this.",
        "- A random split ignores time order and machine identity, so results may be optimistic for future data.",
        "- Costs (50k per missed failure, 2k per false alarm) are illustrative - set your own with `--fn-cost` / `--fp-cost`.",
        "- The model classifies the current state; it does not forecast time-to-failure.",
        "",
    ]
    return "\n".join(md)
