import type { Schemas } from "./api/client";
export type Plan = Schemas["ExperimentPlan"];
export type Metric = Schemas["MetricSpec"];
export const METHODS = [
  "two_proportion_ztest",
  "fisher_exact",
  "chi_square",
  "logistic_regression",
  "welch_t",
  "student_t",
  "mann_whitney_u",
  "bootstrap_ci",
  "permutation_test",
] as const;
export function emptyMetric(guardrail = false): Metric {
  return {
    key: "",
    name: "",
    type: "binary",
    direction: "increase",
    column: "",
    is_guardrail: guardrail,
    tolerance: guardrail ? 0 : null,
  };
}
export function emptyPlan(): Plan {
  return {
    name: "",
    description: "",
    business_objective: "",
    target_population: "",
    inclusion_criteria: [],
    exclusion_criteria: [],
    stopping_rules: "",
    hypothesis_null: "",
    hypothesis_alternative: "",
    randomization_unit: "user",
    analysis_unit: "user",
    arms: [
      { key: "control", name: "", is_control: true, allocation: 0.5 },
      { key: "treatment", name: "", is_control: false, allocation: 0.5 },
    ],
    primary_metric: emptyMetric(),
    mde: { type: "absolute", value: 0.01 },
    alpha: 0.05,
    power: 0.8,
    sidedness: "two-sided",
    analysis_method: "two_proportion_ztest",
    multiple_comparison_strategy: "holm",
    secondary_metrics: [],
    guardrail_metrics: [],
  };
}
export function allocationValid(plan: Plan): boolean {
  return (
    plan.arms.length >= 2 &&
    plan.arms.length <= 8 &&
    plan.arms.every(
      (a) => Number.isFinite(a.allocation) && a.allocation > 0 && a.allocation <= 1,
    ) &&
    plan.arms.filter((a) => a.is_control).length === 1 &&
    Math.abs(plan.arms.reduce((sum, a) => sum + a.allocation, 0) - 1) <= 1e-6 &&
    new Set(plan.arms.map((a) => a.key)).size === plan.arms.length
  );
}
