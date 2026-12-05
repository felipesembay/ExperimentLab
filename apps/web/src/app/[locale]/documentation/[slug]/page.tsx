import { notFound } from "next/navigation";
import { getTranslations } from "next-intl/server";
import { Link } from "@/i18n/navigation";
import { METHOD_DOCUMENTS, methodDocument } from "@/lib/method-documents";
import { loadMethodDocument } from "@/lib/method-source";
import { MethodMarkdown } from "@/components/documentation/markdown";
import { PageHeading } from "@/components/workspace/fields";

export function generateStaticParams() {
  return METHOD_DOCUMENTS.map(({ slug }) => ({ slug }));
}
export default async function Page({
  params,
}: {
  params: Promise<{ locale: string; slug: string }>;
}) {
  const { slug, locale } = await params;
  if (!methodDocument(slug)) notFound();
  const doc = await loadMethodDocument(slug);
  if (!doc) notFound();
  const t = await getTranslations("Documentation");
  return (
    <div className="min-w-0 space-y-6">
      <PageHeading
        title={t("title")}
        description={t(`documents.${doc.slug}.description`)}
      />
      <Link className="text-primary underline" href="/documentation">
        {t("back")}
      </Link>
      <p>{t("languageNote")}</p>
      <p className="break-all font-mono text-xs">
        {t("source", { path: `docs/${doc.source}` })}
      </p>
      <details>
        <summary>{t("fingerprint")}</summary>
        <p className="break-all font-mono text-xs">{doc.sha256}</p>
      </details>
      <MethodMarkdown
        markdown={doc.markdown}
        source={doc.source}
        locale={locale}
        tableLabel={t("table")}
      />
    </div>
  );
}
