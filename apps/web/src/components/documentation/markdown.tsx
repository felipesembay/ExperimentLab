import { Children, isValidElement, type ReactNode } from "react";
import Markdown from "react-markdown";
import remarkGfm from "remark-gfm";
import { documentLink } from "@/lib/method-documents";

function text(children: ReactNode): string {
  return Children.toArray(children)
    .map((child) =>
      typeof child === "string" || typeof child === "number"
        ? String(child)
        : isValidElement<{ children?: ReactNode }>(child)
          ? text(child.props.children)
          : "",
    )
    .join("");
}
/** Repository Markdown only; raw HTML, MDX and image loading are disabled. */
export function MethodMarkdown({
  markdown,
  source,
  locale,
  tableLabel,
}: {
  markdown: string;
  source: string;
  locale: string;
  tableLabel: string;
}) {
  const counts = new Map<string, number>();
  function id(children: ReactNode) {
    const base = text(children)
      .normalize("NFKC")
      .toLowerCase()
      .replace(/[^\p{L}\p{N}_ -]/gu, "")
      .replace(/ /g, "-");
    const count = counts.get(base) ?? 0;
    counts.set(base, count + 1);
    return base + (count ? `-${count}` : "");
  }
  return (
    <article
      lang="en"
      className="min-w-0 space-y-4 break-words rounded-xl border bg-card p-4 text-sm leading-relaxed md:p-6 [&_a]:text-primary [&_a]:underline [&_code]:break-words [&_code]:font-mono [&_li]:my-1 [&_ol]:list-decimal [&_ol]:pl-6 [&_ul]:list-disc [&_ul]:pl-6"
    >
      <Markdown
        remarkPlugins={[remarkGfm]}
        skipHtml
        disallowedElements={["img"]}
        components={{
          h1: ({ children }) => (
            <h2 id={id(children)} className="scroll-mt-6 text-xl font-semibold">
              {children}
            </h2>
          ),
          h2: ({ children }) => (
            <h3 id={id(children)} className="scroll-mt-6 pt-3 text-lg font-semibold">
              {children}
            </h3>
          ),
          h3: ({ children }) => (
            <h4 id={id(children)} className="scroll-mt-6 pt-2 text-base font-semibold">
              {children}
            </h4>
          ),
          h4: ({ children }) => (
            <h5 id={id(children)} className="font-semibold">
              {children}
            </h5>
          ),
          h5: ({ children }) => (
            <h6 id={id(children)} className="font-semibold">
              {children}
            </h6>
          ),
          h6: ({ children }) => (
            <h6 id={id(children)} className="font-semibold">
              {children}
            </h6>
          ),
          a: ({ href, children }) => (
            <a href={documentLink(href ?? "", source, locale)}>{children}</a>
          ),
          table: ({ children }) => (
            <div
              role="region"
              aria-label={tableLabel}
              tabIndex={0}
              className="max-w-full overflow-x-auto rounded border"
            >
              <table className="w-full border-collapse text-left text-sm [&_td]:border-t [&_td]:p-3 [&_th]:p-3 [&_th]:font-semibold">
                {children}
              </table>
            </div>
          ),
          th: ({ children }) => <th scope="col">{children}</th>,
          pre: ({ children }) => (
            <pre
              tabIndex={0}
              className="max-w-full overflow-auto rounded border bg-muted p-3 text-xs"
            >
              {children}
            </pre>
          ),
          blockquote: ({ children }) => (
            <blockquote className="border-l-4 pl-4 text-muted-foreground">
              {children}
            </blockquote>
          ),
        }}
      >
        {markdown}
      </Markdown>
    </article>
  );
}
