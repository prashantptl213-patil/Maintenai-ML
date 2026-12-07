/**
 * Design tokens shared by CSS-in-JS spots and every chart.
 *
 * Colour rules (palette validated for colour-blind separation on white):
 *   - Categorical colours belong to *entities* and never move: Random Forest
 *     is aqua on every page.
 *   - Most charts use emphasis instead of rainbow: the thing that matters is
 *     coloured, everything else is grey.
 *   - Status colours (low / elevated / high / critical) mean risk and nothing
 *     else, and always travel with an icon and a text label.
 *   - Text uses the ink colours, never a series colour.
 */
import type { RiskLevel } from "./types";

export const color = {
  page: "#f6f7f9",
  surface: "#ffffff",
  grid: "#eceef1",
  axis: "#c9ced6",

  ink: "#14181f",
  inkMuted: "#5f6773",
  inkFaint: "#8b93a0",

  blue: "#257de0",
  orange: "#f47230",
  aqua: "#00b894",
  yellow: "#f2a600",
  grey: "#c3c9d2",
  greyDark: "#8b93a0",
} as const;

export const modelColor: Record<string, string> = {
  baseline: color.grey,
  logistic_regression: color.blue,
  svm_rbf: color.orange,
  random_forest: color.aqua,
  gradient_boosting: color.yellow,
};

export const modelShortName: Record<string, string> = {
  baseline: "Baseline",
  logistic_regression: "Logistic Regression",
  svm_rbf: "SVM",
  random_forest: "Random Forest",
  gradient_boosting: "Gradient Boosting",
};

/** `color` fills marks; `ink` is the readable text shade of the same hue; `soft` is a badge background. */
export const status: Record<RiskLevel, { color: string; ink: string; soft: string; label: string; icon: string }> = {
  low: { color: "#0aac23", ink: "#067a18", soft: "#e7f7ea", label: "Low risk", icon: "●" },
  elevated: { color: "#e09b00", ink: "#8a5a00", soft: "#fff6e0", label: "Elevated", icon: "▲" },
  high: { color: "#e5703a", ink: "#a8471a", soft: "#fdeee6", label: "High risk", icon: "◆" },
  critical: { color: "#dc3c3d", ink: "#b42526", soft: "#fdebeb", label: "Critical", icon: "■" },
};

/** Most severe first. */
export const RISK_ORDER: RiskLevel[] = ["critical", "high", "elevated", "low"];

/** Shared Recharts axis styling - recessive hairlines, muted ticks. */
export const axisProps = {
  stroke: color.axis,
  tick: { fill: color.inkMuted, fontSize: 12 },
  tickLine: false,
} as const;

export const gridProps = {
  stroke: color.grid,
  vertical: false,
} as const;
