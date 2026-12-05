"use client";
import { useState } from "react";
import { useLocale, useTranslations } from "next-intl";
import { useMutation, useQueryClient } from "@tanstack/react-query";
import { apiWrite } from "@/lib/api/client";
import { useDeployment, useSession } from "@/lib/api/workspace";
import { Button } from "@/components/ui/button";
import { ErrorState } from "@/components/feedback/error-state";
import { LoadingState } from "@/components/feedback/loading-state";
import { Field, Panel } from "./fields";

export function Account() {
  const t = useTranslations("Workspace");
  const demo = useTranslations("Demo");
  const capabilities = useDeployment();
  const locale = useLocale();
  const session = useSession();
  const cache = useQueryClient();
  const [register, setRegister] = useState(false);
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [notice, setNotice] = useState(false);
  const mutation = useMutation({
    mutationFn: async () => {
      if (session.data?.authenticated) {
        await apiWrite("/auth/logout", "POST");
        return;
      }
      if (register && !capabilities.data?.registration_enabled)
        throw new Error("Registration unavailable");
      await apiWrite(register ? "/auth/register" : "/auth/login", "POST", {
        email,
        password,
        ...(register ? { locale } : {}),
      });
    },
    onSuccess: async () => {
      setPassword("");
      setEmail("");
      setNotice(register && !session.data?.authenticated);
      setRegister(false);
      await cache.cancelQueries();
      cache.removeQueries({
        predicate: (q) => q.queryKey[0] !== "session" && q.queryKey[0] !== "api",
      });
      await cache.invalidateQueries({ queryKey: ["session"] });
    },
  });
  return (
    <Panel title={t("account")}>
      {session.isPending ? (
        <LoadingState />
      ) : session.error ? (
        <ErrorState error={session.error} onRetry={() => void session.refetch()} />
      ) : session.data?.authenticated ? (
        <div className="flex flex-wrap items-center gap-3">
          <p className="min-w-0 break-all">{session.data.user?.email}</p>
          <Button disabled={mutation.isPending} onClick={() => mutation.mutate()}>
            {t("logout")}
          </Button>
        </div>
      ) : (
        <form
          className="grid gap-4 sm:grid-cols-2"
          onSubmit={(e) => {
            e.preventDefault();
            setNotice(false);
            mutation.mutate();
          }}
        >
          <Field
            label={t("email")}
            type="email"
            required
            autoComplete="username"
            value={email}
            onChange={(e) => setEmail(e.target.value)}
            maxLength={254}
          />
          <Field
            label={t("password")}
            type="password"
            required
            minLength={register ? 12 : 1}
            maxLength={128}
            autoComplete={register ? "new-password" : "current-password"}
            value={password}
            onChange={(e) => setPassword(e.target.value)}
          />
          <div className="flex flex-wrap gap-2 sm:col-span-2">
            <Button disabled={mutation.isPending} type="submit">
              {t(register ? "register" : "login")}
            </Button>
            <Button
              type="button"
              variant="outline"
              disabled={mutation.isPending || !capabilities.data?.registration_enabled}
              onClick={() => {
                setRegister(!register);
                mutation.reset();
              }}
            >
              {t(register ? "loginInstead" : "registerInstead")}
            </Button>
          </div>
        </form>
      )}
      {capabilities.data?.environment === "demo" && (
        <p className="text-sm text-muted-foreground">{demo("registrationClosed")}</p>
      )}
      {notice && <p role="status">{t("registered")}</p>}
      {mutation.error && <ErrorState error={mutation.error} />}
    </Panel>
  );
}
