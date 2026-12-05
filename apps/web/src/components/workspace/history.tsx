"use client";
import { useState } from "react";
import { useLocale, useTranslations } from "next-intl";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import {
  apiGet,
  apiWrite,
  apiExport,
  type ExportFormat,
  type Schemas,
} from "@/lib/api/client";
import { useSession } from "@/lib/api/workspace";
import { Link } from "@/i18n/navigation";
import { Button } from "@/components/ui/button";
import { ErrorState } from "@/components/feedback/error-state";
import { EmptyState } from "@/components/feedback/empty-state";
import { LoadingState } from "@/components/feedback/loading-state";
import { StatusBadge } from "@/components/feedback/status-badge";
import { Choice, PageHeading, Panel, Pagination } from "./fields";
import { RunReport } from "./analysis";

export function HistoryPage() {
  const session = useSession();
  return <HistoryWorkspace key={session.data?.user?.id ?? "guest"} session={session} />;
}
function HistoryWorkspace({ session }: { session: ReturnType<typeof useSession> }) {
  const t = useTranslations("History");
  const a = useTranslations("Analysis");
  const w = useTranslations("Workspace");
  const locale = useLocale();
  const owner = session.data?.user?.id;
  const active = !!session.data?.authenticated;
  const [experiment, setExperiment] = useState("");
  const [status, setStatus] = useState("");
  const [type, setType] = useState("");
  const [experimentOffset, setExperimentOffset] = useState(0);
  const [offset, setOffset] = useState(0);
  const [selected, setSelected] = useState<string[]>([]);
  const [compareIds, setCompareIds] = useState<string[]>([]);
  const [runId, setRunId] = useState("");
  const experiments = useQuery({
    queryKey: ["experiments", owner, experimentOffset],
    enabled: active,
    queryFn: ({ signal }) =>
      apiGet("/experiments", { signal, query: { limit: 20, offset: experimentOffset } }),
  });
  const history = useQuery({
    queryKey: ["history", owner, experiment, status, type, offset],
    enabled: active,
    queryFn: ({ signal }) =>
      apiGet("/runs", {
        signal,
        query: {
          limit: 20,
          offset,
          ...(experiment ? { experiment_id: experiment } : {}),
          ...(status ? { status } : {}),
          ...(type ? { run_type: type } : {}),
        },
      }),
  });
  const run = useQuery({
    queryKey: ["analysisRun", owner, runId],
    enabled: active && !!runId,
    queryFn: ({ signal }) =>
      apiGet("/runs/{identifier}", { signal, params: { identifier: runId } }),
    refetchInterval: (q) =>
      !q.state.error &&
      q.state.data &&
      ["queued", "running"].includes(q.state.data.status)
        ? 1000
        : false,
  });
  const comparison = useQuery({
    queryKey: ["runComparison", owner, compareIds],
    enabled: active && compareIds.length >= 2,
    queryFn: ({ signal }) =>
      apiGet("/runs/compare", { signal, query: { ids: compareIds } }),
    refetchInterval: (q) =>
      !q.state.error &&
      q.state.data?.runs.some((r) => ["queued", "running"].includes(r.status))
        ? 1000
        : false,
  });
  function filter(setter: (v: string) => void, value: string) {
    setter(value);
    setOffset(0);
  }
  return (
    <div className="min-w-0 space-y-6">
      <PageHeading title={t("title")} description={t("description")} />
      {session.isPending ? (
        <LoadingState />
      ) : session.error ? (
        <ErrorState error={session.error} onRetry={() => void session.refetch()} />
      ) : !active ? (
        <p>{w("signInToWrite")}</p>
      ) : (
        <>
          <Panel title={t("filters")}>
            <div className="grid gap-4 sm:grid-cols-3">
              <div className="space-y-2">
                <Choice
                  label={w("chooseExperiment")}
                  value={experiment}
                  onChange={(v) => filter(setExperiment, v)}
                  options={[
                    ["", t("allExperiments")],
                    ...(experiments.data?.experiments.map(
                      (e) => [e.id, e.name] as [string, string],
                    ) ?? []),
                  ]}
                />
                <Pagination
                  offset={experimentOffset}
                  count={experiments.data?.experiments.length ?? 0}
                  onChange={(v) => {
                    setExperimentOffset(v);
                    filter(setExperiment, "");
                  }}
                />
              </div>
              <Choice
                label={t("statusFilter")}
                value={status}
                onChange={(v) => filter(setStatus, v)}
                options={[
                  ["", t("allStatuses")],
                  ...(["queued", "running", "succeeded", "failed"] as const).map(
                    (s) => [s, a(`states.${s}`)] as [string, string],
                  ),
                ]}
              />
              <Choice
                label={t("typeFilter")}
                value={type}
                onChange={(v) => filter(setType, v)}
                options={[
                  ["", t("allTypes")],
                  ["quality", a("qualityTitle")],
                  ["frequentist", a("frequentistTitle")],
                ]}
              />
            </div>
            <Button variant="outline" onClick={() => void history.refetch()}>
              {t("refresh")}
            </Button>
            {experiments.error && <ErrorState error={experiments.error} />}
          </Panel>
          <Panel title={t("runs")}>
            <p className="text-sm text-muted-foreground">{t("paginationNote")}</p>
            {history.isPending ? (
              <LoadingState />
            ) : history.error ? (
              <ErrorState error={history.error} onRetry={() => void history.refetch()} />
            ) : !history.data.runs.length ? (
              <EmptyState title={t("empty")} />
            ) : (
              <div
                role="region"
                aria-label={t("runs")}
                tabIndex={0}
                className="overflow-x-auto"
              >
                <table className="w-full text-left text-sm">
                  <caption className="sr-only">{t("runs")}</caption>
                  <thead>
                    <tr>
                      {(
                        [
                          "select",
                          "run",
                          "created",
                          "state",
                          "method",
                          "classification",
                        ] as const
                      ).map((k) => (
                        <th key={k} scope="col" className="p-2">
                          {t(k)}
                        </th>
                      ))}
                    </tr>
                  </thead>
                  <tbody>
                    {history.data.runs.map((row) => (
                      <tr key={row.id} className="border-t">
                        <td className="p-2">
                          <input
                            type="checkbox"
                            aria-label={t("selectRun", { id: row.id })}
                            checked={selected.includes(row.id)}
                            disabled={!selected.includes(row.id) && selected.length >= 10}
                            onChange={(e) =>
                              setSelected(
                                e.target.checked
                                  ? [...selected, row.id]
                                  : selected.filter((id) => id !== row.id),
                              )
                            }
                          />
                        </td>
                        <th scope="row" className="p-2">
                          <Button variant="outline" onClick={() => setRunId(row.id)}>
                            {row.id}
                          </Button>
                        </th>
                        <td className="whitespace-nowrap p-2">
                          <time dateTime={row.created_at}>
                            {new Intl.DateTimeFormat(locale, {
                              dateStyle: "medium",
                              timeStyle: "short",
                            }).format(new Date(row.created_at))}
                          </time>
                        </td>
                        <td className="p-2">{a(`states.${row.status as "queued"}`)}</td>
                        <td className="p-2 font-mono text-xs">{row.method}</td>
                        <td className="p-2">
                          {w(row.classification as "synthetic")}
                          {row.classification === "synthetic" && (
                            <StatusBadge kind="synthetic" />
                          )}
                          {row.run_type === "frequentist" && (
                            <StatusBadge
                              kind={row.confirmatory ? "confirmatory" : "exploratory"}
                            />
                          )}
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            )}
            <Pagination
              offset={offset}
              count={history.data?.runs.length ?? 0}
              onChange={setOffset}
            />
            <p role="status">{t("selected", { count: selected.length })}</p>
            <div className="flex flex-wrap gap-3">
              <Button
                disabled={selected.length < 2 || selected.length > 10}
                onClick={() => setCompareIds([...selected])}
              >
                {t("compare")}
              </Button>
              <Button
                variant="outline"
                onClick={() => {
                  setSelected([]);
                  setCompareIds([]);
                }}
              >
                {t("clear")}
              </Button>
            </div>
          </Panel>
          {runId &&
            (run.isPending ? (
              <LoadingState />
            ) : run.error ? (
              <ErrorState error={run.error} onRetry={() => void run.refetch()} />
            ) : (
              <div className="space-y-4">
                <RunActions
                  key={`${owner}-${run.data.id}`}
                  run={run.data}
                  onReplay={(id) => {
                    setRunId(id);
                    void history.refetch();
                  }}
                />
                <RunReport run={run.data} />
              </div>
            ))}
          {compareIds.length >= 2 &&
            (comparison.isPending ? (
              <LoadingState />
            ) : comparison.error ? (
              <ErrorState
                error={comparison.error}
                onRetry={() => void comparison.refetch()}
              />
            ) : (
              <ComparisonReport comparison={comparison.data} />
            ))}
        </>
      )}
    </div>
  );
}

export function RunActions({
  run,
  onReplay,
}: {
  run: Schemas["RunView"];
  onReplay: (id: string) => void;
}) {
  const t = useTranslations("History");
  const cache = useQueryClient();
  const [format, setFormat] = useState<ExportFormat>("json");
  const [notice, setNotice] = useState(false);
  const replay = useMutation({
    mutationFn: () =>
      apiWrite<Schemas["RunView"]>(
        "/runs/{identifier}/rerun",
        "POST",
        {},
        { identifier: run.id },
      ),
    onSuccess: (next) => {
      onReplay(next.id);
      void cache.invalidateQueries({ queryKey: ["history"] });
    },
  });
  const download = useMutation({
    mutationFn: () => apiExport(run.id, format),
    onSuccess: ({ blob, filename }) => {
      const url = URL.createObjectURL(blob);
      try {
        const anchor = document.createElement("a");
        anchor.href = url;
        anchor.download = filename;
        document.body.append(anchor);
        anchor.click();
        anchor.remove();
        setNotice(true);
      } finally {
        setTimeout(() => URL.revokeObjectURL(url), 1000);
      }
    },
  });
  return (
    <Panel title={t("actions")}>
      <p>{t("replayNote")}</p>
      <div className="flex flex-wrap items-end gap-3">
        <Button
          disabled={run.status !== "succeeded" || replay.isPending}
          onClick={() => replay.mutate()}
        >
          {t("rerun")}
        </Button>
        <Choice
          label={t("format")}
          value={format}
          onChange={(v) => {
            setFormat(v as ExportFormat);
            setNotice(false);
          }}
          options={[
            ["json", t("json")],
            ["csv", t("csv")],
            ["md", t("md")],
          ]}
        />
        <Button
          variant="outline"
          disabled={run.status !== "succeeded" || download.isPending}
          onClick={() => {
            setNotice(false);
            download.mutate();
          }}
        >
          {t("download")}
        </Button>
        <Link
          className="text-sm underline"
          href={{
            pathname: run.run_type === "quality" ? "/quality" : "/analysis",
            query: { run: run.id },
          }}
        >
          {t("openRun")}
        </Link>
      </div>
      {run.status !== "succeeded" && <p>{t("completedOnly")}</p>}
      {replay.error && <ErrorState error={replay.error} />}{" "}
      {download.error && <ErrorState error={download.error} />}{" "}
      {notice && <p role="status">{t("downloaded")}</p>}
    </Panel>
  );
}

export function ComparisonReport({
  comparison,
}: {
  comparison: Schemas["RunComparison"];
}) {
  const t = useTranslations("History");
  return (
    <Panel title={t("comparison")}>
      <p>{t("comparisonNote")}</p>
      <dl className="space-y-3">
        <div>
          <dt>{t("sameInputs")}</dt>
          <dd>{t(comparison.same_inputs ? "yes" : "no")}</dd>
        </div>
        <div>
          <dt>{t("outputMatch")}</dt>
          <dd>
            {t(
              comparison.exact_output_match === null
                ? "notComparable"
                : comparison.exact_output_match
                  ? "yes"
                  : "no",
            )}
          </dd>
        </div>
        <div>
          <dt>{t("differences")}</dt>
          <dd>
            {comparison.differing_inputs.length ? (
              <ul className="list-inside list-disc font-mono text-xs">
                {comparison.differing_inputs.map((key) => (
                  <li key={key}>{key}</li>
                ))}
              </ul>
            ) : (
              t("none")
            )}
          </dd>
        </div>
      </dl>
      <p className="text-sm text-muted-foreground" lang="en">
        {comparison.note}
      </p>
      <div className="grid min-w-0 gap-4 xl:grid-cols-2">
        {comparison.runs.map((run) => (
          <RunReport key={run.id} run={run} />
        ))}
      </div>
    </Panel>
  );
}
