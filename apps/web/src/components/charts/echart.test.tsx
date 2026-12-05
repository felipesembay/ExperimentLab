import { render, screen } from "@testing-library/react";
import { describe, it, expect, vi } from "vitest";
import { EChart } from "./echart";
vi.mock("next-themes", () => ({ useTheme: () => ({ resolvedTheme: "light" }) }));
vi.mock("./theme", () => ({ readDocumentChartTheme: () => ({}) }));
vi.mock("./echarts", () => ({
  echarts: {
    init: (el: HTMLElement) => ({
      setOption: () => {
        el.innerHTML = '<svg xmlns="http://www.w3.org/2000/svg"><circle r="10"/></svg>';
      },
      resize: () => {},
      dispose: () => {
        el.innerHTML = "";
      },
    }),
  },
}));
describe("chart accessible surface", () => {
  it("exposes one named image and hides the renderer's duplicate image", () => {
    const { container } = render(
      <EChart build={() => ({})} height={300} label="Synthetic planning curve" />,
    );
    expect(screen.getAllByRole("img")).toHaveLength(1);
    expect(screen.getByRole("img", { name: "Synthetic planning curve" })).toBeVisible();
    expect(container.querySelector("svg")).toHaveAttribute("aria-hidden", "true");
  });
});
