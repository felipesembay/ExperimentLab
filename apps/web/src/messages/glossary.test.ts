import { describe, expect, it } from "vitest";

import en from "./en.json";
import ptBR from "./pt-BR.json";

/**
 * Educational texts must obey docs/statistics/interpretation-rules.md. Same
 * patterns as the engine's negative tests (packages/core/tests/unit/
 * test_interpretation.py), applied to every user-facing message.
 */
const FORBIDDEN = [
  /probability (that )?the null/i,
  /null hypothesis is (true|false)/i,
  /due to chance/i,
  /\bproves?\b/i,
  /confirms? (that )?there is no effect/i,
  /no effect exists/i,
  /chance (that )?the treatment is better/i,
  /observed power/i,
  /\bprobably\b/i,
  /probabilidade de a hipótese nula/i,
  /\bprova(m)?\b/i,
  /não há efeito/i,
  /poder observado/i,
];

type Tree = { [key: string]: string | Tree };
function strings(tree: Tree): string[] {
  return Object.values(tree).flatMap((v) => (typeof v === "string" ? [v] : strings(v)));
}

describe.each([
  ["en", en],
  ["pt-BR", ptBR],
])("%s messages follow interpretation rules", (_, catalog) => {
  it.each(FORBIDDEN.map((re) => [re.source, re] as const))("never say /%s/", (_, re) => {
    for (const text of strings(catalog as Tree)) expect(text).not.toMatch(re);
  });

  it("defines every glossary term with a name and a definition", () => {
    for (const [key, entry] of Object.entries(catalog.Glossary)) {
      expect(entry.term.trim(), key).not.toBe("");
      expect(entry.definition.length, key).toBeGreaterThan(40);
    }
  });

  it("pairs intervals with point estimates and keeps power prospective", () => {
    const g = catalog.Glossary;
    expect(g.confidenceInterval.definition).toMatch(/point estimate|estimativa pontual/);
    expect(g.power.definition).toMatch(/before the experiment|antes do experimento/);
  });
});
