import { test, expect } from "@playwright/test";
import { execFileSync } from "node:child_process";
import { account } from "../e2e/helpers";
import { seedAnalysis } from "../e2e/synthetic-analysis";

/** This project is registered only by the owned, disposable Compose runner. */
test("queued synthetic analysis and object data survive database/API restart", async ({
  page,
}) => {
  const compose: string[] = JSON.parse(
    process.env.PAGES_E2E_COMPOSE_COMMAND_JSON ?? "[]",
  );
  if (!compose.some((arg) => /^experimentlab-e2e-[a-f0-9]{12}$/.test(arg)))
    throw new Error("Use the disposable Compose runner");
  const control = (...args: string[]) =>
    execFileSync(compose[0], [...compose.slice(1), ...args], {
      stdio: "pipe",
      timeout: 40000,
    });
  await account(page);
  const ids = await seedAnalysis(page);
  control("stop", "worker");
  const queued = await page.evaluate(async (ids) => {
    const csrf = await (await fetch("/api/v1/auth/csrf")).json();
    const response = await fetch(`/api/v1/experiments/${ids.experiment}/runs`, {
      method: "POST",
      headers: { "Content-Type": "application/json", "X-CSRF-Token": csrf.csrf_token },
      body: JSON.stringify({
        run_type: "frequentist",
        plan_version_id: ids.plan,
        dataset_version_id: ids.version,
        mapping_id: ids.mapping,
        seed: 713,
      }),
    });
    if (response.status !== 202) throw new Error(await response.text());
    return response.json();
  }, ids);
  expect(queued.status).toBe("queued");
  control("restart", "db", "api");
  await expect
    .poll(
      async () => {
        try {
          const response = await page.request.get("/api/v1/auth/session");
          return response.ok() && (await response.json()).authenticated;
        } catch {
          return false;
        }
      },
      { timeout: 30000 },
    )
    .toBe(true);
  expect(
    (await (await page.request.get(`/api/v1/runs/${queued.id}`)).json()).status,
  ).toBe("queued");
  control("start", "worker");
  await page.goto(`/en/analysis?run=${queued.id}`);
  await expect(page.getByRole("status").filter({ hasText: /^Completed$/ })).toBeVisible({
    timeout: 30000,
  });
  const result = await (await page.request.get(`/api/v1/runs/${queued.id}`)).json();
  expect(result.seed).toBe(713);
  expect(result.result.quality.overall_status).toBe("valid");
  expect(result.result.comparisons[0].result.p_value).not.toBeNull();
  expect(
    (await page.request.get(`/api/v1/dataset-versions/${ids.version}/preview`)).status(),
  ).toBe(200);
});
