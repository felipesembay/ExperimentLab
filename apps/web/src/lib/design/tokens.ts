/** Read custom-property declarations of `:root` and `.dark` from a CSS source. */
export type ThemeName = "light" | "dark";

function block(css: string, selector: string): string {
  const re = new RegExp(`(^|\\n)${selector.replace(".", "\\.")}\\s*\\{([^}]*)\\}`);
  const m = re.exec(css);
  if (!m) throw new Error(`No ${selector} block`);
  return m[2];
}

function declarations(body: string): Map<string, string> {
  const out = new Map<string, string>();
  for (const m of body.matchAll(/--([\w-]+)\s*:\s*([^;]+);/g)) out.set(m[1], m[2].trim());
  return out;
}

/** Theme tokens; `.dark` overrides `:root`. */
export function parseThemeTokens(css: string): Record<ThemeName, Map<string, string>> {
  const light = declarations(block(css, ":root"));
  const dark = new Map([...light, ...declarations(block(css, ".dark"))]);
  return { light, dark };
}
