"use client";

import {
  BeakerIcon,
  CircleAlertIcon,
  CircleCheckIcon,
  CircleDashedIcon,
  CircleHelpIcon,
  CircleXIcon,
  CompassIcon,
  InfoIcon,
  LockIcon,
  TriangleAlertIcon,
  type LucideIcon,
} from "lucide-react";
import { useTranslations } from "next-intl";

import { Badge } from "@/components/ui/badge";
import type { Schemas } from "@/lib/api/client";
import { cn } from "@/lib/utils";

export type Tone = "success" | "warning" | "danger" | "info" | "neutral" | "synthetic";

/** Tones pair a token colour with an icon and text: status is never colour-only. */
const TONE_CLASS: Record<Tone, string> = {
  success: "border-success/40 bg-success-subtle text-success",
  warning: "border-warning/40 bg-warning-subtle text-warning",
  danger: "border-danger/40 bg-danger-subtle text-danger",
  info: "border-info/40 bg-info-subtle text-info",
  synthetic: "border-synthetic/40 bg-synthetic-subtle text-synthetic",
  neutral: "border-border bg-muted text-muted-foreground",
};

type QualityStatus = Schemas["QualityStatus"];
type CheckStatus = Schemas["CheckStatus"];
type Severity = Schemas["Severity"];

const QUALITY: Record<QualityStatus, [Tone, LucideIcon]> = {
  valid: ["success", CircleCheckIcon],
  warning: ["warning", TriangleAlertIcon],
  invalid: ["danger", CircleXIcon],
  insufficient_information: ["neutral", CircleHelpIcon],
};
const CHECK: Record<CheckStatus, [Tone, LucideIcon]> = {
  pass: ["success", CircleCheckIcon],
  fail: ["danger", CircleXIcon],
  skipped: ["neutral", CircleDashedIcon],
};
const SEVERITY: Record<Severity, [Tone, LucideIcon]> = {
  info: ["info", InfoIcon],
  warning: ["warning", TriangleAlertIcon],
  critical: ["danger", CircleAlertIcon],
};

export type StatusBadgeProps =
  | { kind: "quality"; value: QualityStatus }
  | { kind: "check"; value: CheckStatus }
  | { kind: "severity"; value: Severity }
  | { kind: "synthetic" | "exploratory" | "confirmatory" };

function resolve(props: StatusBadgeProps): [Tone, LucideIcon, string] {
  switch (props.kind) {
    case "quality":
      return [...QUALITY[props.value], `quality.${props.value}`];
    case "check":
      return [...CHECK[props.value], `check.${props.value}`];
    case "severity":
      return [...SEVERITY[props.value], `severity.${props.value}`];
    case "synthetic":
      return ["synthetic", BeakerIcon, "synthetic"];
    case "exploratory":
      return ["warning", CompassIcon, "exploratory"];
    case "confirmatory":
      return ["info", LockIcon, "confirmatory"];
  }
}

export function StatusBadge(props: StatusBadgeProps & { className?: string }) {
  const t = useTranslations("Badges");
  const [tone, Icon, key] = resolve(props);
  return (
    <Badge
      variant="outline"
      data-tone={tone}
      className={cn(TONE_CLASS[tone], props.className)}
    >
      <Icon aria-hidden="true" />
      {/* Keys are derived from the typed API enums above. */}
      {t(key as Parameters<typeof t>[0])}
    </Badge>
  );
}
