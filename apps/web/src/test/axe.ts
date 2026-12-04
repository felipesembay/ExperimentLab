import axe from "axe-core";
import { expect } from "vitest";

/**
 * Run axe-core (WCAG 2.0/2.1 A + AA rules) on a rendered container. jsdom has no
 * layout, so `color-contrast` cannot be computed here: token contrast is
 * verified mathematically in src/lib/design/color.test.ts instead.
 */
export async function expectNoAxeViolations(container: Element): Promise<void> {
  const result = await axe.run(container, {
    runOnly: { type: "tag", values: ["wcag2a", "wcag2aa", "wcag21a", "wcag21aa"] },
    rules: { "color-contrast": { enabled: false } },
  });
  const summary = result.violations.map(
    (v) => `${v.id}: ${v.help} (${v.nodes.map((n) => n.target.join(" ")).join(", ")})`,
  );
  expect(summary).toEqual([]);
}
