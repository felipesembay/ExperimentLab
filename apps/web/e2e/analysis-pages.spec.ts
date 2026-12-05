import { test, expect, type Page } from "@playwright/test";
import { account, accessible } from "./helpers";
import { seedAnalysis as seed } from "./synthetic-analysis";

async function selectInputs(page: Page, ids: Awaited<ReturnType<typeof seed>>) {
  await page
    .getByLabel("Choose experiment", { exact: true })
    .selectOption(ids.experiment);
  await page.getByLabel("Plan version", { exact: true }).selectOption(ids.plan);
  await page.getByLabel("Dataset", { exact: true }).selectOption(ids.dataset);
  await page.getByLabel("Dataset version", { exact: true }).selectOption(ids.version);
  await page.getByLabel("Column mapping", { exact: true }).selectOption(ids.mapping);
}
async function enqueue(page: Page) {
  const queued = page.waitForResponse(
    (r) => r.url().endsWith("/runs") && r.request().method() === "POST",
  );
  await page.getByRole("button", { name: "Enqueue analysis", exact: true }).click();
  const response = await queued;
  expect(response.status()).toBe(202);
  const row = await response.json();
  await expect(page.getByRole("status").filter({ hasText: /^Completed$/ })).toBeVisible({
    timeout: 30000,
  });
  const final = await page.request.get(`/api/v1/runs/${row.id}`);
  return final.json();
}

test("owned quality → frequentist worker report agrees with API and stops polling", async ({
  page,
}) => {
  const errors: string[] = [];
  page.on("pageerror", (e) => errors.push(e.message));
  await account(page);
  const ids = await seed(page);
  await page.goto("/en/quality");
  await selectInputs(page, ids);
  const quality = await enqueue(page);
  expect(quality.result.comparisons).toEqual([]);
  await expect(page.getByText("Data quality checks", { exact: true })).toBeVisible();
  await accessible(page);
  await page.goto("/en/analysis");
  await selectInputs(page, ids);
  const run = await enqueue(page);
  expect(run.confirmatory).toBe(true);
  expect(run.result.quality.overall_status).toBe("valid");
  await expect(page.getByText("Confirmatory", { exact: true })).toBeVisible();
  await expect(page.getByRole("img").locator("svg")).toHaveCount(3);
  const raw = run.result.comparisons[0].result.p_value;
  const formatted = new Intl.NumberFormat("en", { maximumSignificantDigits: 7 }).format(
    raw,
  );
  await expect(
    page.getByText("Raw p-value", { exact: true }).locator(".."),
  ).toContainText(formatted);
  await page.getByText("Parameters and provenance", { exact: true }).click();
  await expect(
    page.locator("details[open] > pre").filter({ hasText: '"source_sha256"' }),
  ).toBeVisible();
  let polls = 0;
  page.on("request", (r) => {
    if (r.url().endsWith(`/runs/${run.id}`)) polls++;
  });
  await page.waitForTimeout(1500);
  expect(polls).toBe(0);
  await accessible(page);
  expect(errors).toEqual([]);
});

test("invalid synthetic quality and explicit method override remain exploratory", async ({
  page,
}) => {
  await account(page);
  const ids = await seed(page, true);
  await page.goto("/en/analysis");
  await selectInputs(page, ids);
  await page
    .getByLabel("Method for outcome", { exact: true })
    .selectOption("fisher_exact");
  const run = await enqueue(page);
  expect(run.confirmatory).toBe(false);
  expect(run.result.quality.overall_status).toBe("invalid");
  await expect(page.getByText("Exploratory", { exact: true })).toBeVisible();
  await expect(page.getByText("Invalid", { exact: true })).toBeVisible();
  await expect(page.getByRole("button", { name: /ship|release/i })).toHaveCount(0);
  await expect(
    page.getByText("Estimated absolute difference", { exact: true }),
  ).toHaveCount(0);
  await accessible(page);
});

test("seeded simulation job, uncertainty, bounded rejection and pt-BR mobile", async ({
  page,
}) => {
  const errors: string[] = [];
  page.on("pageerror", (e) => errors.push(e.message));
  await account(page);
  await page.goto("/en/simulation");
  await page.getByLabel("Monte Carlo replications", { exact: true }).fill("100");
  await page.getByLabel("Random seed", { exact: true }).fill("42");
  await page.getByRole("button", { name: "Enqueue simulation", exact: true }).click();
  await expect(page.getByRole("status").filter({ hasText: /^Completed$/ })).toBeVisible({
    timeout: 30000,
  });
  await expect(
    page.getByRole("columnheader", { name: "Monte Carlo SE", exact: true }),
  ).toBeVisible();
  await accessible(page);
  await page.getByLabel("Control sample size", { exact: true }).fill("10000");
  await page.getByLabel("Monte Carlo replications", { exact: true }).fill("1000");
  await page.getByRole("button", { name: "Enqueue simulation", exact: true }).click();
  await expect(page.getByRole("main").getByRole("alert")).toContainText("422");
  await page.setViewportSize({ width: 390, height: 844 });
  await page.goto("/pt-BR/simulation");
  await page.getByLabel("Cenário", { exact: true }).selectOption("peeking");
  await page.getByLabel("Repetições Monte Carlo", { exact: true }).fill("100");
  await page.getByRole("button", { name: "Enfileirar simulação", exact: true }).click();
  await expect(page.getByRole("status").filter({ hasText: /^Concluída$/ })).toBeVisible({
    timeout: 30000,
  });
  await expect(
    page.getByRole("rowheader", {
      name: "Erro tipo I em qualquer inspeção (sem ajuste)",
      exact: true,
    }),
  ).toBeVisible();
  expect(
    await page.evaluate(() => document.documentElement.scrollWidth > window.innerWidth),
  ).toBe(false);
  await accessible(page);
  expect(errors).toEqual([]);
});
