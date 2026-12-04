"use client";

import { useTranslations } from "next-intl";

import { Skeleton } from "@/components/ui/skeleton";
import { cn } from "@/lib/utils";

/** Skeleton placeholder announced politely to assistive technology. */
export function LoadingState({
  label,
  lines = 3,
  className,
}: {
  /** Localized text for screen readers; defaults to "Loading…". */
  label?: string;
  lines?: number;
  className?: string;
}) {
  const t = useTranslations("States");
  return (
    <div role="status" aria-busy="true" className={cn("space-y-2", className)}>
      <span className="sr-only">{label ?? t("loading")}</span>
      {Array.from({ length: lines }, (_, i) => (
        <Skeleton
          key={i}
          aria-hidden="true"
          className={cn("h-4", ["w-2/3", "w-1/2", "w-3/5", "w-4/5"][i % 4])}
        />
      ))}
    </div>
  );
}
