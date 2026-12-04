// @vitest-environment node
import { readFileSync } from "node:fs";
import { fileURLToPath } from "node:url";

import { describe, expect, it } from "vitest";

import { contrastRatio, parseColor, toHex } from "./color";
import { CONTRAST_PAIRS, MIN_RATIO } from "./contrast-pairs";
import { parseThemeTokens } from "./tokens";

const css = readFileSync(
  fileURLToPath(new URL("../../app/globals.css", import.meta.url)),
  "utf8",
);
const themes = parseThemeTokens(css);

describe("colour maths", () => {
  it("matches WCAG reference ratios", () => {
    expect(contrastRatio("#ffffff", "#000000")).toBeCloseTo(21, 6);
    expect(contrastRatio("#777777", "#ffffff")).toBeCloseTo(4.48, 2);
    expect(contrastRatio("#0072b2", "#ffffff")).toBeCloseTo(5.19, 2);
  });

  it("converts oklch to sRGB", () => {
    expect(toHex(parseColor("oklch(1 0 0)"))).toBe("#ffffff");
    expect(toHex(parseColor("oklch(0 0 0)"))).toBe("#000000");
    // CSS Color 4 reference: oklch(0.628 0.2577 29.23) ≈ #ff0000.
    expect(toHex(parseColor("oklch(0.628 0.2577 29.23)"))).toBe("#ff0000");
  });

  it("rejects colours with alpha", () => {
    expect(() => parseColor("oklch(1 0 0 / 10%)")).toThrow();
  });
});

describe.each(["light", "dark"] as const)("WCAG 2.1 AA tokens — %s theme", (theme) => {
  const tokens = themes[theme];
  it.each(CONTRAST_PAIRS.map((p) => [`${p.fg} on ${p.bg}`, p] as const))(
    "%s",
    (_, pair) => {
      const fg = tokens.get(pair.fg);
      const bg = tokens.get(pair.bg);
      expect(fg, pair.fg).toBeDefined();
      expect(bg, pair.bg).toBeDefined();
      expect(contrastRatio(fg!, bg!)).toBeGreaterThanOrEqual(MIN_RATIO[pair.kind]);
    },
  );
});
