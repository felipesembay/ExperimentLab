import { readFile } from "node:fs/promises";
import { resolve } from "node:path";
import { createHash } from "node:crypto";
import { methodDocument } from "./method-documents";

/** Server/build-only: caller input never becomes a filesystem path. */
export async function loadMethodDocument(slug: string) {
  const document = methodDocument(slug);
  if (!document) return null;
  const markdown = await readFile(
    resolve(process.cwd(), "../../docs", document.source),
    "utf8",
  );
  return {
    ...document,
    markdown,
    sha256: createHash("sha256").update(markdown).digest("hex"),
  };
}
