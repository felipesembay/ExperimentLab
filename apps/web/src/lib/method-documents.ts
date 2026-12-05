/** Exact repository files permitted in the public method reader. */
export const METHOD_DOCUMENTS = [
  { slug: "conventions", source: "statistics/conventions.md" },
  { slug: "power-analysis", source: "statistics/power-analysis.md" },
  { slug: "frequentist-mvp", source: "statistics/frequentist-mvp.md" },
  { slug: "data-quality", source: "statistics/data-quality.md" },
  { slug: "interpretation-rules", source: "statistics/interpretation-rules.md" },
  { slug: "validation-protocol", source: "statistics/validation-protocol.md" },
  { slug: "simulation-lab", source: "statistics/simulation-lab.md" },
  { slug: "decision-rules", source: "statistics/decision-rules.md" },
  { slug: "references", source: "references.md" },
] as const;
export type MethodSlug = (typeof METHOD_DOCUMENTS)[number]["slug"];
export function methodDocument(slug: string) {
  return METHOD_DOCUMENTS.find((d) => d.slug === slug);
}

/** Resolve links without fetching documents or allowing executable URL schemes. */
export function documentLink(
  href: string,
  source: string,
  locale: string,
): string | undefined {
  if (!href || href.startsWith("//")) return undefined;
  if (href.startsWith("#")) return href;
  if (/^(https?:|mailto:)/i.test(href)) return href;
  if (/^[a-z][a-z0-9+.-]*:/i.test(href)) return undefined;
  try {
    const url = new URL(href, `https://repository.invalid/docs/${source}`);
    const included = METHOD_DOCUMENTS.find(
      (d) => `/docs/${d.source}` === decodeURI(url.pathname),
    );
    if (included) return `/${locale}/documentation/${included.slug}${url.hash}`;
    return `https://github.com/felipesembay/ExperimentLab/blob/main${url.pathname}${url.hash}`;
  } catch {
    return undefined;
  }
}
