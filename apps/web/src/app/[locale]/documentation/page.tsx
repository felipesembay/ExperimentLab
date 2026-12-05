import { getTranslations } from "next-intl/server";
import { Link } from "@/i18n/navigation";
import { METHOD_DOCUMENTS } from "@/lib/method-documents";
import { PageHeading } from "@/components/workspace/fields";
export default async function Page() {
  const t = await getTranslations("Documentation");
  return (
    <div className="space-y-6">
      <PageHeading title={t("title")} description={t("description")} />
      <p>{t("languageNote")}</p>
      <ul className="grid gap-4 sm:grid-cols-2">
        {METHOD_DOCUMENTS.map((doc) => (
          <li key={doc.slug}>
            <Link
              className="block h-full space-y-2 rounded-xl border bg-card p-5 hover:border-primary"
              href={`/documentation/${doc.slug}`}
            >
              <h2 className="font-semibold text-primary underline">
                {t(`documents.${doc.slug}.title`)}
              </h2>
              <p className="text-sm text-muted-foreground">
                {t(`documents.${doc.slug}.description`)}
              </p>
            </Link>
          </li>
        ))}
      </ul>
    </div>
  );
}
