/**
 * Minimal colour maths for WCAG checks: CSS hex and oklch() → sRGB → relative
 * luminance (WCAG 2.1 §1.4.3 definition). Alpha colours are rejected on purpose:
 * their contrast depends on what is underneath.
 */

export type Rgb = readonly [number, number, number]; // gamma-encoded sRGB, 0..1

function clamp01(x: number): number {
  return Math.min(1, Math.max(0, x));
}

function parseHex(value: string): Rgb {
  const hex = value.slice(1);
  const full =
    hex.length === 3
      ? hex
          .split("")
          .map((c) => c + c)
          .join("")
      : hex;
  if (!/^[0-9a-f]{6}$/i.test(full)) throw new Error(`Unsupported hex colour: ${value}`);
  return [0, 2, 4].map((i) => parseInt(full.slice(i, i + 2), 16) / 255) as unknown as Rgb;
}

function encodeSrgb(linear: number): number {
  const c = clamp01(linear);
  return c <= 0.0031308 ? 12.92 * c : 1.055 * c ** (1 / 2.4) - 0.055;
}

/** OKLCH → sRGB (Björn Ottosson's OKLab matrices), clipped to gamut. */
function parseOklch(value: string): Rgb {
  const m = /^oklch\(\s*([\d.]+)(%?)\s+([\d.]+)\s+([\d.]+)(?:deg)?\s*\)$/i.exec(value);
  if (!m) throw new Error(`Unsupported oklch colour (alpha not allowed): ${value}`);
  const L = Number(m[1]) / (m[2] ? 100 : 1);
  const C = Number(m[3]);
  const h = (Number(m[4]) * Math.PI) / 180;
  const a = C * Math.cos(h);
  const b = C * Math.sin(h);
  const l_ = (L + 0.3963377774 * a + 0.2158037573 * b) ** 3;
  const m_ = (L - 0.1055613458 * a - 0.0638541728 * b) ** 3;
  const s_ = (L - 0.0894841775 * a - 1.291485548 * b) ** 3;
  const r = 4.0767416621 * l_ - 3.3077115913 * m_ + 0.2309699292 * s_;
  const g = -1.2684380046 * l_ + 2.6097574011 * m_ - 0.3413193965 * s_;
  const bl = -0.0041960863 * l_ - 0.7034186147 * m_ + 1.707614701 * s_;
  return [encodeSrgb(r), encodeSrgb(g), encodeSrgb(bl)];
}

export function parseColor(value: string): Rgb {
  const v = value.trim();
  if (v.startsWith("#")) return parseHex(v);
  if (v.toLowerCase().startsWith("oklch(")) return parseOklch(v);
  throw new Error(`Unsupported colour: ${value}`);
}

function linearize(c: number): number {
  return c <= 0.04045 ? c / 12.92 : ((c + 0.055) / 1.055) ** 2.4;
}

export function relativeLuminance(rgb: Rgb): number {
  const [r, g, b] = rgb.map(linearize);
  return 0.2126 * r + 0.7152 * g + 0.0722 * b;
}

/** WCAG contrast ratio, 1..21. */
export function contrastRatio(a: string, b: string): number {
  const la = relativeLuminance(parseColor(a));
  const lb = relativeLuminance(parseColor(b));
  const [hi, lo] = la > lb ? [la, lb] : [lb, la];
  return (hi + 0.05) / (lo + 0.05);
}

/** Hex string for an sRGB triple (used to hand colours to canvas/SVG renderers). */
export function toHex(rgb: Rgb): string {
  return `#${rgb
    .map((c) =>
      Math.round(clamp01(c) * 255)
        .toString(16)
        .padStart(2, "0"),
    )
    .join("")}`;
}
