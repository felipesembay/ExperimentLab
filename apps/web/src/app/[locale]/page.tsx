import { useTranslations } from "next-intl";

import { SystemStatus } from "@/components/system/system-status";

export default function StatusPage() {
  const t = useTranslations("Status");
  return (
    <div className="mx-auto max-w-4xl space-y-6">
      <div className="space-y-1">
        <h1 className="text-2xl font-semibold tracking-tight">{t("title")}</h1>
        <p className="text-muted-foreground">{t("description")}</p>
      </div>
      <SystemStatus />
    </div>
  );
}
