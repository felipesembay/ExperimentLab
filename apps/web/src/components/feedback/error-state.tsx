"use client";

import { CircleAlertIcon, RefreshCwIcon } from "lucide-react";
import { useTranslations } from "next-intl";

import { Button } from "@/components/ui/button";
import { ApiError } from "@/lib/api/client";
import { cn } from "@/lib/utils";

/** Localized description of any failure; RFC 9457 details and request ID when present. */
export function ErrorMessage({ error }: { error: unknown }) {
  const t = useTranslations("Errors");
  if (error instanceof ApiError && error.problem) {
    return (
      <>
        <p>
          {t("problem", { status: error.problem.status, detail: error.problem.detail })}
        </p>
        <p className="text-xs text-muted-foreground">
          {t("requestId", { requestId: error.problem.request_id })}
        </p>
      </>
    );
  }
  if (error instanceof ApiError && error.kind === "unavailable") {
    return <p>{t("unavailable", { status: error.status ?? 0 })}</p>;
  }
  if (error instanceof ApiError && error.kind === "invalid_response") {
    return <p>{t("invalidResponse")}</p>;
  }
  return <p>{t("network")}</p>;
}

/** Error panel with optional retry. Uses role="alert" so the failure is announced. */
export function ErrorState({
  error,
  onRetry,
  retrying = false,
  className,
}: {
  error: unknown;
  onRetry?: () => void;
  retrying?: boolean;
  className?: string;
}) {
  const t = useTranslations("Errors");
  return (
    <div className={cn("space-y-3 text-sm", className)}>
      <div role="alert" className="flex gap-2 text-danger">
        <CircleAlertIcon aria-hidden="true" className="mt-0.5 size-4 shrink-0" />
        <div className="space-y-1">
          <ErrorMessage error={error} />
        </div>
      </div>
      {onRetry && (
        <Button variant="outline" size="sm" onClick={onRetry} disabled={retrying}>
          <RefreshCwIcon aria-hidden="true" className={cn(retrying && "animate-spin")} />
          {t("retry")}
        </Button>
      )}
    </div>
  );
}
