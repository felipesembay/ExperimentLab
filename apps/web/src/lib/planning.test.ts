import { describe, it, expect } from "vitest";
import { emptyPlan, allocationValid } from "./plan";
import { axisValues, defaultPower, designRequest } from "./power-design";

describe("explicit prospective design serialization", () => {
  it.each(["n", "power", "mde"] as const)(
    "omits unknown %s and preserves known assumptions",
    (solve) => {
      const input = {
        ...defaultPower,
        solve,
        alpha: 0.01,
        ratio: 2,
        direction: "decrease" as const,
        sidedness: "less" as const,
      };
      const request = designRequest(input);
      expect(request.alpha).toBe(0.01);
      expect(request.allocation_ratio).toBe(2);
      expect(request.direction).toBe("decrease");
      expect(request.sidedness).toBe("less");
      expect("n_control" in request).toBe(solve !== "n");
      expect("mde" in request).toBe(solve !== "mde");
      expect("power" in request).toBe(solve !== "power");
    },
  );
  it("does not infer equal variances, baseline or a different test", () => {
    const request = designRequest({
      ...defaultPower,
      metric: "continuous",
      sd: 2,
      sdTreatment: 5,
      effectType: "relative",
    });
    expect(request).toMatchObject({
      metric_type: "continuous",
      sd_control: 2,
      sd_treatment: 5,
      baseline_mean: 0.1,
      equal_variances: false,
      mde: { type: "relative", value: 0.01 },
    });
  });
  it("inflates only explicitly selected cluster sizing", () => {
    expect(designRequest(defaultPower)).not.toHaveProperty("cluster");
    expect(designRequest({ ...defaultPower, cluster: true })).toHaveProperty(
      "cluster.icc",
      0.01,
    );
    expect(
      designRequest({ ...defaultPower, cluster: true, solve: "power" }),
    ).not.toHaveProperty("cluster");
  });
  it.each([
    "",
    "1,",
    "NaN,2",
    "1,Infinity",
    "0,2",
    "-1,2",
    "2,1",
    "1,1",
    Array.from({ length: 51 }, (_, i) => i + 1).join(","),
  ])("rejects ambiguous axes %s", (text) => {
    expect(() => axisValues(text)).toThrow();
  });
  it("preserves explicit nonuniform axes", () => {
    expect(axisValues("0.001, 0.01, 0.2")).toEqual([0.001, 0.01, 0.2]);
  });
  it("requires explicit allocation rather than silently normalizing", () => {
    const plan = emptyPlan();
    expect(allocationValid(plan)).toBe(true);
    expect(
      allocationValid({
        ...plan,
        arms: [{ ...plan.arms[0], allocation: 0.8 }, plan.arms[1]],
      }),
    ).toBe(false);
    expect(
      allocationValid({
        ...plan,
        arms: plan.arms.map((a) => ({ ...a, is_control: true })),
      }),
    ).toBe(false);
    expect(
      allocationValid({
        ...plan,
        arms: [plan.arms[0], { ...plan.arms[1], key: "control" }],
      }),
    ).toBe(false);
  });
});

describe("small design effects remain visible", () => {
  it("does not round an API MDE axis value to zero", async () => {
    const { createFormatter } = await import("../components/charts/format");
    const format = createFormatter("en", "number", { significantDigits: 6 });
    expect(format.value(0.005)).toBe("0.005");
    expect(format.value(1e-12)).not.toBe("0");
    const pt = createFormatter("pt-BR", "number", { significantDigits: 6 });
    expect(pt.value(0.005)).toBe("0,005");
  });
});
