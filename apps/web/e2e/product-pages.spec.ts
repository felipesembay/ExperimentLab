import { test, expect } from "@playwright/test";
import { account, accessible } from "./helpers";

test("synthetic upload → preview → explicit immutable mapping → logout isolation", async ({
  page,
}) => {
  const errors: string[] = [];
  page.on("pageerror", (e) => errors.push(e.message));
  await account(page);
  await page.goto("/en/datasets");
  await page
    .getByLabel("Dataset name", { exact: true })
    .fill("synthetic browser dataset");
  await page.getByLabel("CSV or Parquet file").setInputFiles({
    name: "synthetic.csv",
    mimeType: "text/csv",
    buffer: Buffer.from(
      "id,arm,outcome,before\n1,0,0,10\n2,1,1,20\n3,0,1,15\n4,1,0,25\n",
    ),
  });
  await page.getByLabel("Data classification", { exact: true }).selectOption("synthetic");
  await page.getByRole("button", { name: "Upload dataset", exact: true }).click();
  await expect(page).toHaveURL(/\/en\/datasets\/[a-f0-9-]+$/);
  const privateURL = page.url();
  await expect(page.getByRole("table")).toBeVisible();
  await page.getByLabel("Unit identifier column", { exact: true }).selectOption("id");
  await page.getByLabel("Treatment column", { exact: true }).selectOption("arm");
  await page
    .getByRole("group", { name: "Outcome columns (at least one)", exact: true })
    .getByLabel("outcome", { exact: true })
    .check();
  await page
    .getByRole("group", { name: "Pre-treatment covariates", exact: true })
    .getByLabel("before", { exact: true })
    .check();
  await page.getByLabel("Raw value 1", { exact: true }).fill("0");
  await page.getByLabel("Plan arm key 1", { exact: true }).fill("control");
  await page.getByLabel("Raw value 2", { exact: true }).fill("1");
  await page.getByLabel("Plan arm key 2", { exact: true }).fill("treatment");
  await page.getByRole("button", { name: "Save new mapping", exact: true }).click();
  await expect(page.getByText(/Mapping saved:/)).toBeVisible();
  await expect(page.locator("pre").filter({ hasText: '"before"' })).toHaveCount(1);
  await accessible(page);
  await page
    .getByRole("navigation", { name: "Navigation", exact: true })
    .getByRole("link", { name: "Overview", exact: true })
    .click();
  await page.getByRole("button", { name: "Sign out", exact: true }).click();
  await expect(page.getByRole("button", { name: "Sign in", exact: true })).toBeVisible();
  await page
    .getByRole("navigation", { name: "Navigation", exact: true })
    .getByRole("link", { name: "Data catalog", exact: true })
    .click();
  await expect(
    page.getByRole("heading", { name: "Data catalog", exact: true }).first(),
  ).toBeVisible();
  await expect(
    page.getByRole("link", { name: "synthetic browser dataset", exact: true }),
  ).toHaveCount(0);
  await page.goto(privateURL);
  await expect(page.getByRole("main").getByRole("alert")).toContainText("404");
  expect(errors).toEqual([]);
});

test("synthetic pre-registration → hashed lock → reasoned version → diff", async ({
  page,
}) => {
  await account(page);
  await page.goto("/en/experiments");
  await page
    .getByLabel("Experiment name", { exact: true })
    .fill("Synthetic preregistered browser plan");
  await page.getByLabel("Null hypothesis", { exact: true }).fill("Synthetic equal rates");
  await page
    .getByLabel("Alternative hypothesis", { exact: true })
    .fill("Synthetic unequal rates");
  await page.getByLabel("Arm 1 name", { exact: true }).fill("Synthetic control");
  await page.getByLabel("Arm 2 name", { exact: true }).fill("Synthetic treatment");
  await page.getByLabel("Metric key", { exact: true }).fill("outcome");
  await page.getByLabel("Metric name", { exact: true }).fill("Synthetic outcome");
  await page.getByLabel("Normalized outcome column", { exact: true }).fill("outcome");
  await page.getByRole("button", { name: "Save draft", exact: true }).click();
  await expect(
    page.getByRole("button", { name: "Lock saved plan", exact: true }),
  ).toBeEnabled();
  await page.getByRole("button", { name: "Lock saved plan", exact: true }).click();
  await expect(page.getByLabel("Experiment name", { exact: true })).toBeDisabled();
  await page.getByRole("button", { name: "Create new version", exact: true }).click();
  await page
    .getByLabel("Experiment name", { exact: true })
    .fill("Synthetic revised browser plan");
  await page
    .getByLabel("Reason for change", { exact: true })
    .fill("Synthetic preregistration amendment");
  await page.getByRole("button", { name: "Save new version", exact: true }).click();
  await expect(
    page.getByRole("button", { name: "Lock saved plan", exact: true }),
  ).toBeEnabled();
  await page.getByLabel("Compare from version", { exact: true }).fill("1");
  await page.getByLabel("Compare to version", { exact: true }).fill("2");
  await expect(page.getByLabel("Plan differences", { exact: true })).toContainText(
    "/name",
  );
  await expect(
    page.getByRole("heading", { name: "Plan versions and diff", exact: true }),
  ).toBeVisible();
});

test("anonymous prospective calculations use API contracts and real SVG curves", async ({
  page,
}) => {
  const errors: string[] = [];
  page.on("pageerror", (e) => errors.push(e.message));
  await page.goto("/en/power");
  const resultResponse = page.waitForResponse(
    (r) =>
      r.url().endsWith("/api/v1/power/two-proportions") &&
      r.request().method() === "POST",
  );
  await page.getByRole("button", { name: "Calculate design", exact: true }).click();
  const response = await resultResponse;
  expect(response.status()).toBe(200);
  const body = await response.json();
  await expect(
    page.getByRole("heading", { name: "Calculated design", exact: true }),
  ).toBeVisible();
  await expect(page.getByLabel("Total units", { exact: true })).toHaveValue(
    String(body.result.n_total),
  );
  await page.getByRole("button", { name: "Calculate duration", exact: true }).click();
  await expect(
    page.getByRole("heading", { name: "Calculated design", exact: true }),
  ).toHaveCount(2);
  await page.getByRole("button", { name: "Calculate curve", exact: true }).click();
  await expect(page.getByRole("img")).toBeVisible();
  await expect(page.getByRole("img").locator("svg")).toBeVisible();
  await page.getByLabel("Solve for", { exact: true }).selectOption("power");
  const fixed = page.waitForResponse(
    (r) => r.url().endsWith("/power/two-proportions") && r.request().method() === "POST",
  );
  await page.getByRole("button", { name: "Calculate design", exact: true }).click();
  const fixedResponse = await fixed;
  expect(fixedResponse.request().postDataJSON()).not.toHaveProperty("power");
  expect(fixedResponse.status()).toBe(200);
  await page.getByLabel("Metric type", { exact: true }).selectOption("continuous");
  const meanReply = page.waitForResponse(
    (r) => r.url().endsWith("/power/two-means") && r.request().method() === "POST",
  );
  await page.getByRole("button", { name: "Calculate design", exact: true }).click();
  const means = await meanReply;
  expect(means.status()).toBe(200);
  await expect(
    page.getByText((await means.json()).result.method, { exact: true }),
  ).toBeVisible();
  await page.getByLabel("Solve for", { exact: true }).selectOption("mde");
  const inverseReply = page.waitForResponse(
    (r) => r.url().endsWith("/power/two-means") && r.request().method() === "POST",
  );
  await page.getByRole("button", { name: "Calculate design", exact: true }).click();
  const inverse = await inverseReply;
  expect(inverse.status()).toBe(200);
  expect(inverse.request().postDataJSON()).not.toHaveProperty("mde");
  await page.getByLabel("Solve for", { exact: true }).selectOption("n");
  await page.getByLabel("Metric type", { exact: true }).selectOption("binary");
  await page.getByLabel("Number of treatment arms", { exact: true }).fill("3");
  await page.getByLabel("Cluster sample-size planning", { exact: true }).check();
  const multiReply = page.waitForResponse(
    (r) => r.url().endsWith("/power/multi-arm") && r.request().method() === "POST",
  );
  await page.getByRole("button", { name: "Calculate design", exact: true }).click();
  const multi = await multiReply;
  expect(multi.status()).toBe(200);
  expect((await multi.json()).result.design_effect).toBeGreaterThan(1);
  await page
    .getByLabel("Sensitivity axis", { exact: true })
    .selectOption("power_vs_effect");
  await page.getByRole("button", { name: "Calculate curve", exact: true }).click();
  await expect(page.getByRole("img")).toBeVisible();
  await page.getByText("Show data table", { exact: true }).click();
  await expect(page.getByRole("table").locator("tbody tr").first()).toContainText(
    "0.005",
  );
  await page
    .getByLabel("Sensitivity axis", { exact: true })
    .selectOption("sample_size_vs_mde");
  await page.getByRole("button", { name: "Calculate curve", exact: true }).click();
  await expect(page.getByRole("img").locator("svg")).toBeVisible();

  await accessible(page);
  expect(errors).toEqual([]);
});

test("pt-BR mobile navigation and product forms remain accessible", async ({ page }) => {
  await page.setViewportSize({ width: 390, height: 844 });
  await page.goto("/pt-BR/power");
  await expect(
    page.getByRole("heading", { name: "Análise de poder", exact: true }),
  ).toBeVisible();
  await page.getByRole("button", { name: "Alternar navegação", exact: true }).click();
  await page
    .getByRole("dialog")
    .getByRole("link", { name: "Catálogo de dados", exact: true })
    .click();
  await expect(page).toHaveURL(/\/pt-BR\/datasets$/);
  const overflow = await page.evaluate(
    () => document.documentElement.scrollWidth > window.innerWidth,
  );
  expect(overflow).toBe(false);
});

test("visible validation, forbidden writes and stale hashes preserve user work", async ({
  page,
}) => {
  await account(page);
  await page.goto("/en/experiments");
  await page
    .getByLabel("Experiment name", { exact: true })
    .fill("Synthetic conflict plan");
  await page.getByLabel("Null hypothesis", { exact: true }).fill("Synthetic null");
  await page
    .getByLabel("Alternative hypothesis", { exact: true })
    .fill("Synthetic alternative");
  await page.getByLabel("Arm 1 name", { exact: true }).fill("Synthetic control");
  await page.getByLabel("Arm 2 name", { exact: true }).fill("Synthetic treatment");
  await page.getByLabel("Metric key", { exact: true }).fill("outcome");
  await page.getByLabel("Metric name", { exact: true }).fill("Synthetic outcome");
  await page.getByLabel("Normalized outcome column", { exact: true }).fill("outcome");
  await page.getByLabel("Arm 2 allocation fraction", { exact: true }).fill("0.8");
  await page.getByRole("button", { name: "Save draft", exact: true }).click();
  await expect(page.getByText(/allocations summing to 1/)).toBeVisible();
  await page.getByLabel("Arm 2 allocation fraction", { exact: true }).fill("0.5");
  await page.getByRole("button", { name: "Save draft", exact: true }).click();
  await expect(
    page.getByRole("button", { name: "Lock saved plan", exact: true }),
  ).toBeEnabled();
  await page
    .getByLabel("Experiment name", { exact: true })
    .fill("Synthetic edited but unsaved");
  await page
    .getByLabel("Reason for change", { exact: true })
    .fill("Synthetic stale review");
  // Independently update the draft through the real API as a second editor.
  const result = await page.evaluate(async () => {
    const list = await (await fetch("/api/v1/experiments")).json();
    const id = list.experiments.find(
      (e: { name: string }) => e.name === "Synthetic conflict plan",
    ).id;
    const detail = await (await fetch(`/api/v1/experiments/${id}`)).json();
    const csrf = await (await fetch("/api/v1/auth/csrf")).json();
    return (
      await fetch(`/api/v1/experiments/${id}/plan-versions/1`, {
        method: "PATCH",
        headers: { "Content-Type": "application/json", "X-CSRF-Token": csrf.csrf_token },
        body: JSON.stringify({
          plan: { ...detail.latest_plan.plan, name: "Synthetic other editor" },
          expected_hash: detail.latest_plan.current_hash,
          change_reason: "Synthetic concurrent edit",
        }),
      })
    ).status;
  });
  expect(result).toBe(200);
  const forbidden = await page.evaluate(
    async () =>
      (
        await fetch("/api/v1/experiments", {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: "{}",
        })
      ).status,
  );
  expect(forbidden).toBe(403);
  await page.getByRole("button", { name: "Save draft", exact: true }).click();
  await expect(page.getByRole("main").getByRole("alert")).toContainText(
    "stale_plan_hash",
  );
  await expect(page.getByLabel("Experiment name", { exact: true })).toHaveValue(
    "Synthetic edited but unsaved",
  );
  await accessible(page);
});
