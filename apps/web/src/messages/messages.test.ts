import { describe, expect, it } from "vitest";

import { routing } from "@/i18n/routing";

import en from "./en.json";
import ptBR from "./pt-BR.json";

type Tree = { [key: string]: string | Tree };

function flatten(tree: Tree, prefix = ""): Map<string, string> {
  const out = new Map<string, string>();
  for (const [key, value] of Object.entries(tree)) {
    const path = prefix ? `${prefix}.${key}` : key;
    if (typeof value === "string") out.set(path, value);
    else for (const [k, v] of flatten(value, path)) out.set(k, v);
  }
  return out;
}

/** ICU argument names, e.g. "{status}" and "{count, plural, …}" → status, count. */
function icuArguments(message: string): string[] {
  return [...message.matchAll(/\{\s*([A-Za-z_][\w]*)\s*[,}]/g)].map((m) => m[1]).sort();
}

const catalogs = { en: flatten(en), "pt-BR": flatten(ptBR) } as const;

describe("message catalogs", () => {
  it("cover every configured locale", () => {
    expect(Object.keys(catalogs).sort()).toEqual([...routing.locales].sort());
  });

  it("pt-BR has exactly the English keys", () => {
    expect([...catalogs["pt-BR"].keys()].sort()).toEqual([...catalogs.en.keys()].sort());
  });

  it.each(Object.entries(catalogs))("%s has no empty messages", (_, catalog) => {
    for (const [key, value] of catalog) {
      expect(value.trim(), key).not.toBe("");
    }
  });

  it("uses the same ICU arguments in every locale", () => {
    for (const [key, value] of catalogs.en) {
      expect(icuArguments(catalogs["pt-BR"].get(key) ?? ""), key).toEqual(
        icuArguments(value),
      );
    }
  });

  it("names each locale in the language switcher", () => {
    for (const locale of routing.locales) {
      expect(catalogs.en.get(`Locale.${locale}`)).toBeTruthy();
    }
  });
});
