import type { Schemas } from "./api/client";
export interface PowerInputs {
  metric: "binary" | "continuous";
  solve: "n" | "power" | "mde";
  baseline: number;
  sd: number;
  sdTreatment: number;
  equalVariances: boolean;
  effect: number;
  effectType: "absolute" | "relative";
  n: number;
  power: number;
  alpha: number;
  ratio: number;
  sidedness: "two-sided" | "greater" | "less";
  direction: "increase" | "decrease";
  cluster: boolean;
  clusterSize: number;
  icc: number;
  cv: number;
}
export const defaultPower: PowerInputs = {
  metric: "binary",
  solve: "n",
  baseline: 0.1,
  sd: 1,
  sdTreatment: 1,
  equalVariances: false,
  effect: 0.01,
  effectType: "absolute",
  n: 1000,
  power: 0.8,
  alpha: 0.05,
  ratio: 1,
  sidedness: "two-sided",
  direction: "increase",
  cluster: false,
  clusterSize: 10,
  icc: 0.01,
  cv: 0,
};
export function designRequest(
  input: PowerInputs,
  solve = input.solve,
): Schemas["Proportions"] | Schemas["Means"] {
  const common = {
    solve_for: solve,
    alpha: input.alpha,
    sidedness: input.sidedness,
    direction: input.direction,
    allocation_ratio: input.ratio,
    ...(solve !== "mde" ? { mde: { type: input.effectType, value: input.effect } } : {}),
    ...(solve !== "n" ? { n_control: input.n } : {}),
    ...(solve !== "power" ? { power: input.power } : {}),
    ...(input.cluster && solve === "n"
      ? {
          cluster: {
            mean_cluster_size: input.clusterSize,
            icc: input.icc,
            cv_cluster_size: input.cv,
          },
        }
      : {}),
  };
  return input.metric === "binary"
    ? { ...common, metric_type: "binary", baseline: input.baseline }
    : {
        ...common,
        metric_type: "continuous",
        sd_control: input.sd,
        sd_treatment: input.sdTreatment,
        equal_variances: input.equalVariances,
        ...(input.baseline > 0 ? { baseline_mean: input.baseline } : {}),
      };
}
export function axisValues(text: string): number[] {
  const parts = text.split(",").map((v) => v.trim());
  const values = parts.map(Number);
  if (
    parts.length < 2 ||
    parts.length > 50 ||
    parts.some((v) => !v) ||
    values.some((v) => !Number.isFinite(v) || v <= 0) ||
    values.some((v, i) => i > 0 && v <= values[i - 1])
  )
    throw new Error("invalid_axis");
  return values;
}
