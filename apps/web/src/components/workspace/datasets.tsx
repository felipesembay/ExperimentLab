"use client";

import { useState } from "react";
import { useParams } from "next/navigation";
import { useTranslations } from "next-intl";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Link, useRouter } from "@/i18n/navigation";
import { apiGet, apiWrite, type Schemas } from "@/lib/api/client";
import { useDeployment, useSession } from "@/lib/api/workspace";
import { Button } from "@/components/ui/button";
import { ErrorState } from "@/components/feedback/error-state";
import { EmptyState } from "@/components/feedback/empty-state";
import { LoadingState } from "@/components/feedback/loading-state";
import { StatusBadge } from "@/components/feedback/status-badge";
import { Choice, Field, PageHeading, Pagination, Panel } from "./fields";

export function DataCatalog() {
  const t = useTranslations("Workspace");
  const demo = useTranslations("Demo");
  const session = useSession();
  const capabilities = useDeployment();
  const cache = useQueryClient();
  const router = useRouter();
  const [offset, setOffset] = useState(0);
  const datasets = useQuery({
    queryKey: ["datasets", session.data?.user?.id ?? "anonymous", offset],
    enabled: !session.isPending,
    queryFn: ({ signal }) =>
      apiGet("/datasets", { signal, query: { limit: 20, offset } }),
  });
  const [name, setName] = useState("");
  const [classification, setClassification] = useState("");
  const [license, setLicense] = useState("");
  const [file, setFile] = useState<File | null>(null);
  const upload = useMutation({
    mutationFn: async () => {
      const form = new FormData();
      if (file) form.set("file", file);
      form.set("name", name);
      form.set("classification", classification);
      if (license) form.set("license", license);
      return apiWrite<Schemas["UploadResult"]>("/datasets/uploads", "POST", form);
    },
    onSuccess: async (data) => {
      await cache.invalidateQueries({ queryKey: ["datasets"] });
      router.push(`/datasets/${data.dataset.id}`);
    },
  });
  return (
    <div className="space-y-6">
      <PageHeading title={t("catalog")} description={t("catalogDescription")} />
      {capabilities.data?.environment === "demo" && (
        <p className="text-sm text-muted-foreground">{demo("catalogNote")}</p>
      )}
      {session.data?.authenticated &&
      !session.data.read_only &&
      capabilities.data?.uploads_enabled ? (
        <Panel title={t("upload")}>
          <form
            className="space-y-4"
            onSubmit={(e) => {
              e.preventDefault();
              upload.mutate();
            }}
          >
            <fieldset disabled={upload.isPending} className="grid gap-4 sm:grid-cols-2">
              <Field
                label={t("datasetName")}
                required
                maxLength={200}
                value={name}
                onChange={(e) => setName(e.target.value)}
              />
              <Field
                label={t("file")}
                type="file"
                accept=".csv,.parquet"
                required
                onChange={(e) => setFile(e.target.files?.[0] ?? null)}
              />
              <Choice
                label={t("classification")}
                required
                value={classification}
                onChange={setClassification}
                options={[
                  ["", t("choose")],
                  ["experimental", t("experimental")],
                  ["observational", t("observational")],
                  ["synthetic", t("synthetic")],
                ]}
              />
              <Field
                label={t("license")}
                maxLength={500}
                value={license}
                onChange={(e) => setLicense(e.target.value)}
              />
              <p className="text-sm text-muted-foreground sm:col-span-2">
                {t("uploadNote")}
              </p>
              <Button type="submit">{t("upload")}</Button>
            </fieldset>
          </form>
          {upload.error && <ErrorState error={upload.error} />}
        </Panel>
      ) : (
        <p>
          {capabilities.data?.environment === "demo"
            ? demo("uploadsClosed")
            : t("signInToWrite")}
        </p>
      )}
      <Panel title={t("catalog")}>
        {datasets.isPending ? (
          <LoadingState />
        ) : datasets.error ? (
          <ErrorState error={datasets.error} onRetry={() => void datasets.refetch()} />
        ) : (
          <>
            {!datasets.data.datasets.length ? (
              <EmptyState title={t("noDatasets")} />
            ) : (
              <ul className="divide-y">
                {datasets.data.datasets.map((d) => (
                  <li
                    key={d.id}
                    className="flex flex-wrap items-center justify-between gap-3 py-4"
                  >
                    <div>
                      <Link
                        className="font-medium text-primary underline underline-offset-4"
                        href={`/datasets/${d.id}`}
                      >
                        {d.name}
                      </Link>
                      <p className="text-sm text-muted-foreground">
                        {t(d.classification)}
                        {t("separator")}
                        {d.license ?? t("unspecifiedLicense")}
                      </p>
                    </div>
                    {d.classification === "synthetic" && <StatusBadge kind="synthetic" />}
                  </li>
                ))}
              </ul>
            )}
            <Pagination
              offset={offset}
              count={datasets.data.datasets.length}
              onChange={setOffset}
            />
          </>
        )}
      </Panel>
    </div>
  );
}

function displayCell(value: unknown): string {
  if (value === null || value === undefined) return "—";
  return typeof value === "object" ? JSON.stringify(value) : String(value);
}

export function DatasetExplorer() {
  const { id } = useParams<{ id: string }>();
  const t = useTranslations("Workspace");
  const session = useSession();
  const [selected, setSelected] = useState("");
  const [mappingOffset, setMappingOffset] = useState(0);
  const dataset = useQuery({
    queryKey: ["dataset", session.data?.user?.id ?? "anonymous", id],
    enabled: !session.isPending,
    queryFn: ({ signal }) =>
      apiGet("/datasets/{identifier}", { signal, params: { identifier: id } }),
  });
  const version = selected || dataset.data?.versions[0]?.id || "";
  const preview = useQuery({
    queryKey: ["preview", session.data?.user?.id ?? "anonymous", version],
    enabled: !!version,
    queryFn: ({ signal }) =>
      apiGet("/dataset-versions/{identifier}/preview", {
        signal,
        params: { identifier: version },
        query: { limit: 20 },
      }),
  });
  const mappings = useQuery({
    queryKey: ["mappings", session.data?.user?.id ?? "anonymous", version, mappingOffset],
    enabled: !!version,
    queryFn: ({ signal }) =>
      apiGet("/dataset-versions/{identifier}/mapping", {
        signal,
        params: { identifier: version },
        query: { limit: 20, offset: mappingOffset },
      }),
  });
  if (dataset.isPending) return <LoadingState />;
  if (dataset.error)
    return <ErrorState error={dataset.error} onRetry={() => void dataset.refetch()} />;
  const writable =
    !!session.data?.authenticated &&
    !session.data.read_only &&
    session.data.user?.id === dataset.data.dataset.owner_id;
  return (
    <div className="min-w-0 space-y-6">
      <PageHeading
        title={dataset.data.dataset.name}
        description={t("explorerDescription")}
      />
      <Link className="text-primary underline" href="/datasets">
        {t("catalog")}
      </Link>
      <p>
        {t(dataset.data.dataset.classification)}
        {t("separator")}
        {dataset.data.dataset.license ?? t("unspecifiedLicense")}
      </p>
      {dataset.data.dataset.classification === "synthetic" && (
        <StatusBadge kind="synthetic" />
      )}
      <Choice
        label={t("datasetVersion")}
        value={version}
        onChange={(v) => {
          setSelected(v);
          setMappingOffset(0);
        }}
        options={dataset.data.versions.map((v) => [
          v.id,
          t("versionRows", { version: v.version, rows: v.row_count }),
        ])}
      />
      <p className="break-all text-xs font-mono">
        {t("checksum")}
        {t("separator")}
        {dataset.data.versions.find((v) => v.id === version)?.sha256}
      </p>
      <Panel title={t("preview")}>
        <p className="text-sm text-muted-foreground">{t("previewNote")}</p>
        {preview.isPending ? (
          <LoadingState />
        ) : preview.error ? (
          <ErrorState error={preview.error} onRetry={() => void preview.refetch()} />
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full text-left text-sm">
              <caption className="sr-only">{t("preview")}</caption>
              <thead>
                <tr>
                  {Object.entries(preview.data.schema).map(([key, type]) => (
                    <th scope="col" key={key} className="p-2">
                      {key}
                      <span className="block font-normal text-muted-foreground">
                        {type}
                      </span>
                    </th>
                  ))}
                </tr>
              </thead>
              <tbody>
                {preview.data.rows.map((row, index) => (
                  <tr key={index} className="border-t">
                    {Object.keys(preview.data.schema).map((key) => (
                      <td key={key} className="max-w-64 break-words p-2">
                        {displayCell(row[key])}
                      </td>
                    ))}
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </Panel>
      {writable && preview.data ? (
        <MappingEditor
          key={version}
          version={version}
          columns={Object.keys(preview.data.schema)}
        />
      ) : (
        <p>{t("readOnly")}</p>
      )}
      <Panel title={t("mappingHistory")}>
        {mappings.isPending ? (
          <LoadingState />
        ) : mappings.error ? (
          <ErrorState error={mappings.error} onRetry={() => void mappings.refetch()} />
        ) : (
          <>
            {!mappings.data.mappings.length ? (
              <EmptyState title={t("noMappings")} />
            ) : (
              mappings.data.mappings.map((m) => (
                <details key={m.id} className="rounded border p-3">
                  <summary className="cursor-pointer break-all">{m.id}</summary>
                  <pre className="mt-3 overflow-x-auto text-xs">
                    {JSON.stringify(m.mapping, null, 2)}
                  </pre>
                </details>
              ))
            )}
            <Pagination
              offset={mappingOffset}
              count={mappings.data.mappings.length}
              onChange={setMappingOffset}
            />
          </>
        )}
      </Panel>
    </div>
  );
}

export function MappingEditor({
  version,
  columns,
}: {
  version: string;
  columns: string[];
}) {
  const t = useTranslations("Workspace");
  const cache = useQueryClient();
  const [unit, setUnit] = useState("");
  const [treatment, setTreatment] = useState("");
  const [outcomes, setOutcomes] = useState<string[]>([]);
  const [covariates, setCovariates] = useState<string[]>([]);
  const [pre, setPre] = useState<string[]>([]);
  const [optional, setOptional] = useState<Record<string, string>>({});
  const [labels, setLabels] = useState([
    { raw: "", arm: "" },
    { raw: "", arm: "" },
  ]);
  const [invalid, setInvalid] = useState(false);
  const mutation = useMutation({
    mutationFn: () => {
      const mapping: Schemas["ColumnMapping"] = {
        user_id: unit,
        treatment,
        outcomes,
        covariates,
        pre_experiment_metrics: pre,
        treatment_labels: Object.fromEntries(labels.map((l) => [l.raw, l.arm])),
        ...Object.fromEntries(Object.entries(optional).filter(([, v]) => v)),
      };
      return apiWrite<Schemas["MappingInfo"]>(
        "/dataset-versions/{identifier}/mapping",
        "PUT",
        mapping,
        { identifier: version },
      );
    },
    onSuccess: () => cache.invalidateQueries({ queryKey: ["mappings"] }),
  });
  const choices: [string, string][] = [
    ["", t("choose")],
    ...columns.map((c) => [c, c] as [string, string]),
  ];
  function checkboxes(label: string, values: string[], set: (v: string[]) => void) {
    return (
      <fieldset className="space-y-2 rounded border p-3">
        <legend className="px-1 text-sm font-medium">{label}</legend>
        <div className="flex flex-wrap gap-4">
          {columns.map((c) => (
            <label key={c} className="flex items-center gap-2 text-sm">
              <input
                type="checkbox"
                checked={values.includes(c)}
                onChange={(e) =>
                  set(e.target.checked ? [...values, c] : values.filter((v) => v !== c))
                }
              />
              {c}
            </label>
          ))}
        </div>
      </fieldset>
    );
  }
  return (
    <Panel title={t("mapping")}>
      <p className="text-sm text-muted-foreground">{t("mappingNote")}</p>
      <form
        className="space-y-4"
        onSubmit={(e) => {
          e.preventDefault();
          const bad =
            !outcomes.length || new Set(labels.map((l) => l.raw)).size !== labels.length;
          setInvalid(bad);
          if (!bad) mutation.mutate();
        }}
      >
        <fieldset disabled={mutation.isPending} className="space-y-4">
          <div className="grid gap-4 sm:grid-cols-2">
            <Choice
              label={t("unitColumn")}
              value={unit}
              onChange={setUnit}
              required
              options={choices}
            />
            <Choice
              label={t("treatmentColumn")}
              value={treatment}
              onChange={setTreatment}
              required
              options={choices}
            />
          </div>
          {checkboxes(t("outcomes"), outcomes, setOutcomes)}
          {checkboxes(t("covariates"), covariates, setCovariates)}
          {checkboxes(t("preMetrics"), pre, setPre)}
          <div className="grid gap-4 sm:grid-cols-2">
            {["timestamp", "revenue", "session_id", "cluster_id"].map((role) => (
              <Choice
                key={role}
                label={t(role as "timestamp" | "revenue" | "session_id" | "cluster_id")}
                value={optional[role] ?? ""}
                onChange={(value) => setOptional({ ...optional, [role]: value })}
                options={choices}
              />
            ))}
          </div>
          <fieldset className="space-y-3 rounded border p-3">
            <legend>{t("treatmentLabels")}</legend>
            <p className="text-sm text-muted-foreground">{t("labelsNote")}</p>
            {labels.map((row, i) => (
              <div key={i} className="grid gap-3 sm:grid-cols-[1fr_1fr_auto]">
                <Field
                  label={t("rawLabel", { index: i + 1 })}
                  required
                  maxLength={128}
                  value={row.raw}
                  onChange={(e) =>
                    setLabels(
                      labels.map((r, j) => (i === j ? { ...r, raw: e.target.value } : r)),
                    )
                  }
                />
                <Field
                  label={t("armLabel", { index: i + 1 })}
                  required
                  maxLength={64}
                  value={row.arm}
                  onChange={(e) =>
                    setLabels(
                      labels.map((r, j) => (i === j ? { ...r, arm: e.target.value } : r)),
                    )
                  }
                />
                <Button
                  type="button"
                  variant="outline"
                  disabled={labels.length <= 2}
                  onClick={() => setLabels(labels.filter((_, j) => j !== i))}
                >
                  {t("remove")}
                </Button>
              </div>
            ))}
            <Button
              type="button"
              variant="outline"
              disabled={labels.length >= 32}
              onClick={() => setLabels([...labels, { raw: "", arm: "" }])}
            >
              {t("addArm")}
            </Button>
          </fieldset>
          <Button type="submit">{t("saveMapping")}</Button>
        </fieldset>
      </form>
      {invalid && (
        <p role="alert" className="text-danger">
          {t("invalidMapping")}
        </p>
      )}
      {mutation.error && <ErrorState error={mutation.error} />}{" "}
      {mutation.data && (
        <p role="status" className="break-all">
          {t("mappingSaved", { id: mutation.data.id })}
        </p>
      )}
    </Panel>
  );
}
