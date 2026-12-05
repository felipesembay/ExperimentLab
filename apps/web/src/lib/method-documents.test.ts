import { describe, it, expect } from "vitest";
import { METHOD_DOCUMENTS, documentLink, methodDocument } from "./method-documents";
import { loadMethodDocument } from "./method-source";

describe("repository method documents", () => {
  it.each(METHOD_DOCUMENTS)("reads the authored source for $slug", async (document) => {
    const actual = await loadMethodDocument(document.slug);
    expect(actual?.markdown).toMatch(/^# /);
    expect(actual?.sha256).toMatch(/^[a-f0-9]{64}$/);
    expect(actual?.source).toBe(document.source);
  });
  it.each(["../references", "../../.env", "%2e%2e%2fsecrets", "unknown"])(
    "rejects unlisted document %s before reading",
    async (slug) => {
      expect(methodDocument(slug)).toBeUndefined();
      expect(await loadMethodDocument(slug)).toBeNull();
    },
  );
  it("maps included links locally and preserves authored reference URLs", () => {
    expect(
      documentLink("../references.md", "statistics/simulation-lab.md", "pt-BR"),
    ).toBe("/pt-BR/documentation/references");
    expect(
      documentLink(
        "validation-protocol.md#2-monte-carlo-acceptance",
        "statistics/simulation-lab.md",
        "en",
      ),
    ).toBe("/en/documentation/validation-protocol#2-monte-carlo-acceptance");
    expect(
      documentLink("../architecture/power-api.md", "statistics/power-analysis.md", "en"),
    ).toBe(
      "https://github.com/felipesembay/ExperimentLab/blob/main/docs/architecture/power-api.md",
    );
    expect(
      documentLink("https://doi.org/10.1214/aoms/1177730491", "references.md", "en"),
    ).toBe("https://doi.org/10.1214/aoms/1177730491");
  });
  it.each([
    "javascript:alert(1)",
    "data:text/html,hi",
    "//evil.invalid/image",
    "file:///etc/passwd",
    "%invalid",
  ])("blocks unsafe/malformed document links %s", (href) => {
    expect(documentLink(href, "references.md", "en")).toBeUndefined();
  });
});
