"use client";

import { useTranslations } from "next-intl";
import type { ReactNode } from "react";

import { cn } from "@/lib/utils";

/**
 * Figure wrapper for every chart: title, description, the chart, notes, and a
 * data table with the exact values (WCAG 1.1.1 text alternative, NFR-07).
 */
export function ChartFrame({
  title,
  description,
  notes,
  table,
  children,
  className,
}: {
  title: string;
  description?: ReactNode;
  notes?: ReactNode;
  table: ReactNode;
  children: ReactNode;
  className?: string;
}) {
  const t = useTranslations("Charts");
  return (
    <figure className={cn("space-y-3 rounded-lg border bg-card p-4", className)}>
      <figcaption className="space-y-1">
        <p className="font-medium">{title}</p>
        {description && (
          <div className="text-sm text-muted-foreground">{description}</div>
        )}
      </figcaption>
      {children}
      {notes && <div className="space-y-1 text-xs text-muted-foreground">{notes}</div>}
      <details className="text-sm">
        <summary className="cursor-pointer text-muted-foreground hover:text-foreground">
          {t("showData")}
        </summary>
        <div className="mt-2 overflow-x-auto">{table}</div>
      </details>
    </figure>
  );
}

/** Minimal accessible table used inside ChartFrame. */
export function DataTable({
  columns,
  rows,
}: {
  columns: readonly string[];
  rows: readonly (readonly ReactNode[])[];
}) {
  return (
    <table className="tabular w-full border-collapse text-left text-sm">
      <thead>
        <tr className="border-b">
          {columns.map((c) => (
            <th key={c} scope="col" className="px-2 py-1 font-medium">
              {c}
            </th>
          ))}
        </tr>
      </thead>
      <tbody>
        {rows.map((cells, i) => (
          <tr key={i} className="border-b last:border-0">
            {cells.map((cell, j) =>
              j === 0 ? (
                <th key={j} scope="row" className="px-2 py-1 font-normal">
                  {cell}
                </th>
              ) : (
                <td key={j} className="px-2 py-1">
                  {cell}
                </td>
              ),
            )}
          </tr>
        ))}
      </tbody>
    </table>
  );
}
