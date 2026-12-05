"use client";
import { useState, useTransition, useSyncExternalStore } from "react";
import { useLocale, useTranslations } from "next-intl";
import { useTheme } from "next-themes";
import { useMutation, useQueryClient } from "@tanstack/react-query";
import { useRouter, usePathname } from "@/i18n/navigation";
import { routing, type AppLocale } from "@/i18n/routing";
import { useSession } from "@/lib/api/workspace";
import { apiWrite } from "@/lib/api/client";
import { Button } from "@/components/ui/button";
import { LoadingState } from "@/components/feedback/loading-state";
import { ErrorState } from "@/components/feedback/error-state";
import { Account } from "./account";
import { Choice, Panel, PageHeading } from "./fields";

const subscribe = () => () => {};
export function SettingsPage() {
  const hydrated = useSyncExternalStore(
    subscribe,
    () => true,
    () => false,
  );
  const t = useTranslations("Settings");
  const themeText = useTranslations("Theme");
  const localeText = useTranslations("Locale");
  const locale = useLocale();
  const { theme, setTheme } = useTheme();
  const router = useRouter();
  const pathname = usePathname();
  const [pending, startTransition] = useTransition();
  const session = useSession();
  const expires = session.data?.expires_at;
  const expiry = expires ? new Date(expires) : null;
  return (
    <div className="space-y-6">
      <PageHeading title={t("title")} description={t("description")} />
      <Panel title={t("preferences")}>
        <p>{t("localPreferences")}</p>
        <div className="grid gap-4 sm:grid-cols-2">
          <Choice
            label={t("appearance")}
            value={hydrated ? (theme ?? "system") : "system"}
            disabled={!hydrated}
            onChange={setTheme}
            options={[
              ["light", themeText("light")],
              ["dark", themeText("dark")],
              ["system", themeText("system")],
            ]}
          />
          <Choice
            label={t("language")}
            value={locale}
            disabled={pending}
            onChange={(value) => {
              if (routing.locales.includes(value as AppLocale))
                startTransition(() =>
                  router.replace(pathname, { locale: value as AppLocale }),
                );
            }}
            options={routing.locales.map((value) => [value, localeText(value)])}
          />
        </div>
      </Panel>
      <Account />
      {session.isPending ? (
        <LoadingState />
      ) : session.error ? (
        <ErrorState error={session.error} />
      ) : session.data?.authenticated ? (
        <Panel title={t("session")}>
          <dl className="grid gap-4 sm:grid-cols-2">
            <div>
              <dt>{t("identity")}</dt>
              <dd className="break-all">{session.data.user?.email}</dd>
            </div>
            <div>
              <dt>{t("expires")}</dt>
              <dd>
                {expiry && !Number.isNaN(expiry.getTime()) ? (
                  <time dateTime={expires}>
                    {new Intl.DateTimeFormat(locale, {
                      dateStyle: "medium",
                      timeStyle: "short",
                    }).format(expiry)}
                  </time>
                ) : (
                  t("unavailable")
                )}
              </dd>
            </div>
          </dl>
          <AllSessions key={session.data.user?.id} />
        </Panel>
      ) : (
        <p>{t("anonymous")}</p>
      )}
    </div>
  );
}
export function AllSessions() {
  const t = useTranslations("Settings");
  const cache = useQueryClient();
  const [confirm, setConfirm] = useState(false);
  const logout = useMutation({
    mutationFn: () => apiWrite("/auth/logout-all", "POST"),
    onSuccess: async () => {
      await cache.cancelQueries();
      cache.removeQueries({
        predicate: (q) => q.queryKey[0] !== "session" && q.queryKey[0] !== "api",
      });
      await cache.invalidateQueries({ queryKey: ["session"] });
    },
  });
  return (
    <div className="space-y-3">
      <p>{t("revokeNote")}</p>
      {confirm ? (
        <div className="space-y-3">
          <p>{t("confirmNote")}</p>
          <div className="flex flex-wrap gap-3">
            <Button disabled={logout.isPending} onClick={() => logout.mutate()}>
              {t("confirmAll")}
            </Button>
            <Button
              variant="outline"
              disabled={logout.isPending}
              onClick={() => setConfirm(false)}
            >
              {t("cancel")}
            </Button>
          </div>
        </div>
      ) : (
        <Button variant="outline" onClick={() => setConfirm(true)}>
          {t("logoutAll")}
        </Button>
      )}
      {logout.error && <ErrorState error={logout.error} />}
    </div>
  );
}
