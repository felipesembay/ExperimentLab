"use client";

import { InfoIcon } from "lucide-react";
import { useTranslations, type Messages } from "next-intl";

import { Popover, PopoverContent, PopoverTrigger } from "@/components/ui/popover";
import { cn } from "@/lib/utils";

export type GlossaryTerm = keyof Messages["Glossary"];

/**
 * Educational hint: an info button opening a popover with a plain-language
 * definition. Click/keyboard/touch accessible (a hover-only tooltip is not).
 * Definitions follow docs/statistics/interpretation-rules.md (tested).
 */
export function GlossaryHint({
  term,
  showTerm = false,
  className,
}: {
  term: GlossaryTerm;
  /** Render the term's name before the button (inline glossary term). */
  showTerm?: boolean;
  className?: string;
}) {
  const t = useTranslations("Glossary");
  const tHint = useTranslations("Hint");
  const name = t(`${term}.term`);
  return (
    <span className={cn("inline-flex items-center gap-1", className)}>
      {showTerm && <span>{name}</span>}
      <Popover>
        <PopoverTrigger asChild>
          <button
            type="button"
            aria-label={tHint("about", { term: name })}
            className="inline-flex size-5 items-center justify-center rounded-full text-muted-foreground hover:text-foreground"
          >
            <InfoIcon aria-hidden="true" className="size-3.5" />
          </button>
        </PopoverTrigger>
        <PopoverContent className="w-80 text-sm" align="start">
          <p className="mb-1 font-medium">{name}</p>
          <p className="text-muted-foreground">{t(`${term}.definition`)}</p>
        </PopoverContent>
      </Popover>
    </span>
  );
}
