import type { Page } from "@playwright/test";
import { emptyPlan } from "../src/lib/plan";

export async function seedAnalysis(page: Page, invalid = false) {
  const plan = emptyPlan();
  plan.name = "Synthetic analysis plan";
  plan.hypothesis_null = "Synthetic equal rates";
  plan.hypothesis_alternative = "Synthetic unequal rates";
  plan.arms[0].name = "Synthetic control";
  plan.arms[1].name = "Synthetic treatment";
  plan.primary_metric = {
    ...plan.primary_metric,
    key: "outcome",
    name: "Synthetic outcome",
    column: "outcome",
  };
  return page.evaluate(
    async ({ plan, invalid }) => {
      const csrf = await (await fetch("/api/v1/auth/csrf")).json();
      const headers = { "X-CSRF-Token": csrf.csrf_token };
      async function post(path: string, body: object, method = "POST") {
        const response = await fetch(`/api/v1${path}`, {
          method,
          headers: { ...headers, "Content-Type": "application/json" },
          body: JSON.stringify(body),
        });
        if (!response.ok)
          throw new Error(`${path}: ${response.status} ${await response.text()}`);
        return response.json();
      }
      const experiment = await post("/experiments", { plan });
      await post(`/experiments/${experiment.experiment.id}/plan-versions/1/lock`, {
        expected_hash: experiment.latest_plan.current_hash,
      });
      const rows = Array.from(
        { length: 200 },
        (_, i) =>
          `${invalid && i >= 100 && i <= 110 ? i - 100 : i},${i < 100 ? 0 : 1},${i % 100 < (i < 100 ? 20 : 30) ? 1 : 0}`,
      ).join("\n");
      const form = new FormData();
      form.set(
        "file",
        new File([`id,arm,outcome\n${rows}\n`], "synthetic.csv", { type: "text/csv" }),
      );
      form.set("name", "Synthetic analysis dataset");
      form.set("classification", "synthetic");
      const response = await fetch("/api/v1/datasets/uploads", {
        method: "POST",
        headers,
        body: form,
      });
      if (!response.ok) throw new Error(await response.text());
      const upload = await response.json();
      const mapping = await post(
        `/dataset-versions/${upload.version.id}/mapping`,
        {
          user_id: "id",
          treatment: "arm",
          outcomes: ["outcome"],
          treatment_labels: { "0": "control", "1": "treatment" },
        },
        "PUT",
      );
      return {
        experiment: experiment.experiment.id,
        plan: experiment.latest_plan.id,
        dataset: upload.dataset.id,
        version: upload.version.id,
        mapping: mapping.id,
      };
    },
    { plan, invalid },
  );
}
