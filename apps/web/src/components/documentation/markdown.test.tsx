import { screen } from "@testing-library/react";
import { describe, it, expect } from "vitest";
import { renderWithProviders } from "@/test/render";
import { expectNoAxeViolations } from "@/test/axe";
import { MethodMarkdown } from "./markdown";

describe("safe method reader", () => {
  it("renders authored tables, formulas, lists, code and local references", async () => {
    const { container } = renderWithProviders(
      <MethodMarkdown
        locale="pt-BR"
        source="statistics/frequentist-mvp.md"
        tableLabel="Tabela dos métodos"
        markdown={
          "# Synthetic method\n\n## Assumptions\n\n- Independent units\n- Δ = θ_T − θ_C\n\n| Method | Assumption |\n|---|---|\n| Welch | Unequal variances |\n\n```python\nsynthetic = True\n```\n\n[References](../references.md)\n\n## Assumptions\n"
        }
      />,
    );
    expect(screen.getByRole("heading", { name: "Synthetic method" })).toHaveAttribute(
      "id",
      "synthetic-method",
    );
    expect(screen.getAllByRole("heading", { name: "Assumptions" })[1]).toHaveAttribute(
      "id",
      "assumptions-1",
    );
    expect(screen.getByRole("table")).toHaveTextContent("Unequal variances");
    expect(screen.getByText("Δ = θ_T − θ_C")).toBeVisible();
    expect(screen.getByRole("link", { name: "References" })).toHaveAttribute(
      "href",
      "/pt-BR/documentation/references",
    );
    expect(container.querySelector("article")).toHaveAttribute("lang", "en");
    await expectNoAxeViolations(container);
  });
  it("never executes HTML/MDX or fetches images from authored Markdown", () => {
    const { container } = renderWithProviders(
      <MethodMarkdown
        locale="en"
        source="references.md"
        tableLabel="Reference table"
        markdown={
          '# Synthetic safety fixture\n\n<script>alert(1)</script>\n\n<img src="https://evil.invalid/x">\n\n![image](https://evil.invalid/tracker)\n\n[unsafe](javascript:alert)\n\n<iframe src="https://evil.invalid/x"/>\n'
        }
      />,
    );
    expect(container.querySelector("script,img,iframe")).toBeNull();
    expect(screen.getByText("unsafe").closest("a")).not.toHaveAttribute("href");
  });
});
