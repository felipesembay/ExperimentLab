import { test, expect, type Page } from "@playwright/test";
import { readFile } from "node:fs/promises";
import { account, accessible } from "./helpers";
import { seedAnalysis } from "./synthetic-analysis";

async function createRun(
  page: Page,
  ids: Awaited<ReturnType<typeof seedAnalysis>>,
  seed = 42,
) {
  const row = await page.evaluate(
    async ({ ids, seed }) => {
      const csrf = await (await fetch("/api/v1/auth/csrf")).json();
      const response = await fetch(`/api/v1/experiments/${ids.experiment}/runs`, {
        method: "POST",
        headers: { "Content-Type": "application/json", "X-CSRF-Token": csrf.csrf_token },
        body: JSON.stringify({
          run_type: "frequentist",
          plan_version_id: ids.plan,
          dataset_version_id: ids.version,
          mapping_id: ids.mapping,
          seed,
          locale: "en",
          confirmatory_requested: true,
        }),
      });
      if (response.status !== 202) throw new Error(await response.text());
      return response.json();
    },
    { ids, seed },
  );
  await expect
    .poll(
      async () => {
        const reply = await page.request.get(`/api/v1/runs/${row.id}`);
        return (await reply.json()).status;
      },
      { timeout: 30000 },
    )
    .toBe("succeeded");
  return row.id as string;
}

test("synthetic history → exact replay → three exports → equality/differences → logout isolation", async ({
  page,
}) => {
  const errors: string[] = [];
  page.on("pageerror", (e) => errors.push(e.message));
  await account(page);
  const ids = await seedAnalysis(page);
  const source = await createRun(page, ids);
  await page.goto("/en/history");
  await page
    .getByLabel("Choose experiment", { exact: true })
    .selectOption(ids.experiment);
  await page.getByLabel("Run status", { exact: true }).selectOption("succeeded");
  await page.getByLabel("Run type", { exact: true }).selectOption("frequentist");
  await page.getByRole("button", { name: source, exact: true }).click();
  const replayResponse = page.waitForResponse(
    (r) => r.url().endsWith(`/runs/${source}/rerun`) && r.request().method() === "POST",
  );
  await page.getByRole("button", { name: "Replay exact inputs", exact: true }).click();
  const response = await replayResponse;
  expect(response.status()).toBe(202);
  expect(response.request().postDataJSON()).toEqual({});
  const replay = (await response.json()).id as string;
  await expect(page.getByRole("status").filter({ hasText: /^Completed$/ })).toBeVisible({
    timeout: 30000,
  });
  await page.getByRole("button", { name: "Refresh history", exact: true }).click();
  await expect(page.getByRole("button", { name: replay, exact: true })).toBeVisible();
  for (const format of ["json", "csv", "md"]) {
    await page.getByLabel("Export format", { exact: true }).selectOption(format);
    const pending = page.waitForEvent("download");
    await page.getByRole("button", { name: "Download results", exact: true }).click();
    const download = await pending;
    expect(download.suggestedFilename()).toBe(`analysis-${replay}.${format}`);
    const path = await download.path();
    expect(path).not.toBeNull();
    const content = await readFile(path!, "utf8");
    expect(content).toContain("synthetic");
    if (format === "json") {
      const value = JSON.parse(content);
      expect(value.run.id).toBe(replay);
      expect(value.run.parameters.seed).toBe(42);
      expect(value.inputs.input_hash).toBeTruthy();
    }
    if (format === "csv") expect(content).toContain("raw_p_value,adjusted_p_value");
    if (format === "md") expect(content).toContain("Reproducibility");
  }
  for (const id of [source, replay])
    await page.getByRole("checkbox", { name: `Select run ${id}`, exact: true }).check();
  await page.getByRole("button", { name: "Compare selected runs", exact: true }).click();
  await expect(
    page.getByText("Exact statistical output match", { exact: true }).locator(".."),
  ).toContainText("Yes");
  await accessible(page);
  await page.getByRole("button", { name: "Clear selection", exact: true }).click();
  const changed = await createRun(page, ids, 43);
  await page.getByRole("button", { name: "Refresh history", exact: true }).click();
  for (const id of [source, changed])
    await page.getByRole("checkbox", { name: `Select run ${id}`, exact: true }).check();
  const compareReply = page.waitForResponse((r) => r.url().includes("/runs/compare?"));
  await page.getByRole("button", { name: "Compare selected runs", exact: true }).click();
  const different = await (await compareReply).json();
  expect(different.same_inputs).toBe(false);
  expect(different.exact_output_match).toBeNull();
  for (const key of different.differing_inputs)
    await expect(page.getByText(key, { exact: true })).toBeVisible();
  await expect(
    page.getByText("Exact statistical output match", { exact: true }).locator(".."),
  ).toContainText("Not evaluated");
  await page.goto("/en/settings");
  await page.getByRole("button", { name: "Sign out", exact: true }).click();
  await page
    .getByRole("navigation", { name: "Navigation", exact: true })
    .getByRole("link", { name: "History", exact: true })
    .click();
  await expect(page.getByRole("checkbox")).toHaveCount(0);
  await expect(page.getByRole("button", { name: source, exact: true })).toHaveCount(0);
  expect((await page.request.get(`/api/v1/runs/${source}/export`)).status()).toBe(401);
  expect(errors).toEqual([]);
});

test("public method documents preserve authored methods, failures and local reference links", async ({
  page,
}) => {
  const errors: string[] = [];
  page.on("pageerror", (e) => errors.push(e.message));
  await page.goto("/en/documentation");
  await page
    .getByRole("link", { name: /Frequentist methods Binary and continuous/ })
    .click();
  await expect(page.locator("article")).toHaveAttribute("lang", "en");
  await expect(
    page.getByRole("heading", { name: "Binary metrics", exact: true }),
  ).toBeVisible();
  await expect(page.getByRole("table").first()).toContainText("Fisher");
  await accessible(page);
  await page.goto("/en/documentation/validation-protocol");
  await expect(page.locator("article")).toContainText("Acceptance failed.");
  await page.setViewportSize({ width: 390, height: 844 });
  await page.goto("/pt-BR/documentation/simulation-lab");
  await expect(page.getByText(/Os documentos oficiais/)).toBeVisible();
  await page.getByRole("link", { name: "verified references", exact: true }).click();
  await expect(page).toHaveURL(/\/pt-BR\/documentation\/references$/);
  await accessible(page);
  expect(
    await page.evaluate(() => document.documentElement.scrollWidth > window.innerWidth),
  ).toBe(false);
  const missing = await page.goto("/en/documentation/not-a-document");
  expect(missing?.status()).toBe(404);
  await expect(
    page.getByRole("heading", { name: "Page not found", exact: true }),
  ).toBeVisible();
  expect(errors).toEqual([]);
});

test("browser preferences persist and explicit all-session revocation reaches another browser", async ({
  page,
  browser,
}) => {
  const errors: string[] = [];
  page.on("pageerror", (e) => errors.push(e.message));
  const email = await account(page);
  const otherContext = await browser.newContext({
    baseURL: process.env.PAGES_E2E_BASE_URL,
  });
  try {
    const other = await otherContext.newPage();
    await other.goto("/en");
    await other.getByLabel("Email", { exact: true }).fill(email);
    await other.getByLabel("Password", { exact: true }).fill("synthetic password 12345");
    await other.getByRole("button", { name: "Sign in", exact: true }).click();
    await expect(
      other.getByRole("button", { name: "Sign out", exact: true }),
    ).toBeVisible();
    await page.goto("/en/settings");
    await page.getByLabel("Appearance", { exact: true }).selectOption("dark");
    await page.reload();
    await expect(page.getByLabel("Appearance", { exact: true })).toHaveValue("dark");
    await expect(page.locator("html")).toHaveClass(/dark/);
    await accessible(page);
    await page.getByLabel("Interface language", { exact: true }).selectOption("pt-BR");
    await expect(page).toHaveURL(/\/pt-BR\/settings$/);
    await page.setViewportSize({ width: 390, height: 844 });
    await expect(page.getByLabel("Aparência", { exact: true })).toHaveValue("dark");
    await accessible(page);
    expect(
      await page.evaluate(() => document.documentElement.scrollWidth > window.innerWidth),
    ).toBe(false);
    await page
      .getByRole("button", { name: "Sair de todas as sessões", exact: true })
      .click();
    await page.getByRole("button", { name: "Cancelar", exact: true }).click();
    expect(
      (await (await other.request.get("/api/v1/auth/session")).json()).authenticated,
    ).toBe(true);
    await page
      .getByRole("button", { name: "Sair de todas as sessões", exact: true })
      .click();
    await page
      .getByRole("button", {
        name: "Confirmar saída em todos os dispositivos",
        exact: true,
      })
      .click();
    await expect(page.getByText(/Você está navegando anonimamente/)).toBeVisible();
    expect(
      (await (await other.request.get("/api/v1/auth/session")).json()).authenticated,
    ).toBe(false);
    expect((await other.request.get("/api/v1/runs")).status()).toBe(401);
    expect(errors).toEqual([]);
  } finally {
    await otherContext.close();
  }
});
