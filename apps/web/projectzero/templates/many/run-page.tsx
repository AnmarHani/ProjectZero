// Copyright (c) 2023-present Plane Software, Inc. and contributors
// SPDX-License-Identifier: AGPL-3.0-only
// See the LICENSE file for details.

import { useEffect, useRef, useState } from "react";
import { observer } from "mobx-react";
import { Link, useParams } from "react-router";
import useSWR from "swr";
import { Button } from "@makeplane/propel/components/button";
import { useTranslation } from "@plane/i18n";
import { useUser } from "@/hooks/store/user";
import { dateAndTime } from "../../i18n/dates";
import { isolated } from "../../i18n/label";
import { useProjectZero } from "../../store/use-projectzero";
import type { TPzError } from "../../services/pz-api.service";
import { isWorking, templateService } from "../../services/template.service";
import type { TRun, TPayload, TPlanProblem } from "../../services/template.service";
import { useAfterRun } from "../use-after-run";
import { cellsOf, rowOf } from "./grid";
import { useColumns } from "./use-columns";
import type { Check } from "./use-row-checks";
import { ManyTable } from "./many-table";
import { Shell } from "./shell";
import { TakeBackDialog } from "./take-back-dialog";
import { RunProgress } from "./run-progress";
import { useWideScreen } from "./launch";

type Instance = NonNullable<TRun["instances"]>[number];
type Result = (run: TRun) => void;

const FailedRows = observer(function FailedRows({
  payload,
  run,
  failed,
  done,
}: {
  payload: TPayload;
  run: TRun;
  failed: Instance[];
  done: Result;
}) {
  const { t } = useTranslation();
  const columns = useColumns(payload, run.project?.id ?? null);
  const [rows, setRows] = useState(() => failed.map((row) => cellsOf(columns, row)));
  const [busy, setBusy] = useState(false);
  const [failure, setFailure] = useState("");
  const [checks, setChecks] = useState<Record<number, Check>>({});
  const retry = async () => {
    if (busy) return;
    setBusy(true);
    setFailure("");
    setChecks({});
    try {
      done(
        await templateService.retryRows(
          run.id,
          failed.map((item, index) => ({ position: item.position, ...rowOf(columns, rows[index]) }))
        )
      );
    } catch (err) {
      const error = err as TPzError;
      const issues = error.details?.rows as { position: number; problems: TPlanProblem[] }[] | undefined;
      if (issues)
        setChecks(
          Object.fromEntries(issues.map((issue) => [failed.findIndex((row) => row.position === issue.position), issue]))
        );
      setFailure(error.message || t("pz-common:try_again"));
    } finally {
      setBusy(false);
    }
  };
  return (
    <section className="flex shrink-0 flex-col items-start gap-3">
      <h2 className="text-body-sm-medium">{t("pz-templates:run.correct")}</h2>
      {!!columns.length && (
        <div className="w-full">
          <ManyTable
            columns={columns}
            rows={rows}
            onChange={(next) => {
              setRows(next);
              setChecks({});
              setFailure("");
            }}
            checks={checks}
            disabled={busy}
            fixed
            limit={failed.length}
            rowNumbers={failed.map((row) => row.position + 1)}
          />
        </div>
      )}
      {failure && (
        <p role="alert" className="text-body-sm-regular text-danger-primary">
          {failure}
        </p>
      )}
      <Button
        variant="primary"
        size="md"
        stretch="auto"
        label={t("pz-templates:run.retry", { count: failed.length })}
        loading={busy}
        disabled={busy}
        onClick={() => void retry()}
      />
    </section>
  );
});

function EditFailures({ run, failed, done }: { run: TRun; failed: Instance[]; done: Result }) {
  const { t, currentLocale } = useTranslation();
  const { data: me } = useUser();
  const id = run.template.id;
  const { data, error } = useSWR(id ? ["pz-retry", me?.id, id, run.version, currentLocale] : null, async () => {
    const latest = await templateService.read(id!);
    return run.version && latest.version?.number !== run.version ? templateService.read(id!, run.version) : latest;
  });
  if (!id || error || (data && !data.payload)) return <p role="alert">{t("pz-templates:use.could_not_read")}</p>;
  if (!data?.payload) return <p>{t("pz-templates:editor.loading")}</p>;
  return (
    <FailedRows
      key={failed.map((row) => row.position).join(",")}
      run={run}
      payload={data.payload}
      failed={failed}
      done={done}
    />
  );
}

function RunResults({ run, done }: { run: TRun; done: Result }) {
  const { workspaceSlug } = useParams();
  const { t } = useTranslation();
  const { templateRuns } = useProjectZero();
  const [pollError, setPollError] = useState(false);
  const [asking, setAsking] = useState(false);
  const [now, setNow] = useState(Date.now);
  const working = isWorking(run);
  const deadline = run.undo_until ? Date.parse(run.undo_until) : 0;
  const rows = run.instances ?? [];
  const failed = rows.filter((row) => row.state === "failed");
  const kept = rows.filter((row) => row.state === "kept");
  const undone = rows.filter((row) => row.state === "undone");
  const finishedUndo = !!(undone.length || kept.length);
  const wide = useWideScreen();
  useEffect(() => {
    if (!working) return;
    return templateRuns.watch(run.id, (latest) => {
      setPollError(!latest);
      if (latest) done(latest);
    });
  }, [run.id, working, templateRuns, done]);
  useEffect(() => {
    if (!deadline || deadline <= now) return;
    const timer = setTimeout(() => setNow(Date.now()), Math.max(1, deadline - Date.now()));
    return () => clearTimeout(timer);
  }, [now, deadline]);
  const link = (root: NonNullable<Instance["root"]>) => {
    const base = "/" + workspaceSlug;
    return root.kind === "work_item"
      ? base + "/browse/" + root.ref + "/"
      : root.kind === "cycle"
        ? base + "/projects/" + root.project_id + "/cycles/" + root.id + "/"
        : base + "/projects/" + root.id + "/issues/";
  };
  const allowed = run.can_undo && deadline > now && (run.kind === "project" || !!run.project);
  return (
    <>
      <div className="flex flex-wrap items-center gap-3 text-body-sm-medium text-primary">
        {run.version && <span>{t("pz-templates:version.number", { number: run.version })}</span>}
        {run.project && <bdi>{run.project.name}</bdi>}
        {finishedUndo ? (
          <p role="status">{t("pz-templates:run.result", { undone: undone.length, kept: kept.length })}</p>
        ) : (
          <RunProgress run={run} />
        )}
        {!working && allowed && (
          <Button
            variant="secondary"
            size="md"
            stretch="auto"
            label={t("pz-templates:run.take_back")}
            onClick={() => setAsking(true)}
          />
        )}
      </div>
      {pollError && <p role="status">{t("pz-templates:use.checking_run")}</p>}
      {run.undo_until && !finishedUndo && deadline <= now && (
        <p className="text-body-sm-regular text-secondary">
          {t("pz-templates:run.closed", { time: dateAndTime(run.undo_until) })}
        </p>
      )}
      <ol className="divide-y divide-subtle rounded-lg border border-subtle text-body-sm-regular">
        {rows.map((row) => (
          <li className="flex flex-wrap items-center gap-3 px-3 py-2" key={row.position}>
            <span className="min-w-6 text-secondary tabular-nums">{row.position + 1}</span>
            <span className="w-28 text-body-sm-medium">{t(`pz-templates:run.state.${row.state}`)}</span>
            {row.root ? (
              <Link className="text-link-primary hover:underline" to={link(row.root)}>
                <bdi dir="ltr">{row.root.ref}</bdi> <bdi>{row.root.name}</bdi>
              </Link>
            ) : (
              <bdi>{row.label}</bdi>
            )}
            {row.error?.message && <span className="text-danger-primary">{row.error.message}</span>}
            {row.kept && (
              <span className="text-secondary">
                {row.kept.by && row.kept.ref
                  ? t("pz-templates:run.changed", {
                      ref: isolated(row.kept.ref),
                      person: isolated(row.kept.by.display_name),
                    })
                  : t("pz-templates:run.kept")}
              </span>
            )}
          </li>
        ))}
      </ol>
      {!working &&
        !finishedUndo &&
        failed.length > 0 &&
        (wide ? <EditFailures run={run} failed={failed} done={done} /> : <p>{t("pz-templates:many.wider")}</p>)}
      {asking && allowed && (
        <TakeBackDialog
          run={run}
          onClose={() => setAsking(false)}
          onDone={(result) => {
            setAsking(false);
            done(result);
          }}
        />
      )}
    </>
  );
}
export function RunPage({ id }: { id: string }) {
  const { t, currentLocale } = useTranslation();
  const { data: me } = useUser();
  const { data, error, mutate } = useSWR(
    ["pz-template-run", me?.id, id, currentLocale],
    () => templateService.runOf(id),
    { revalidateOnFocus: false }
  );
  const afterRun = useAfterRun();
  const refreshed = useRef<TRun | null>(null);
  useEffect(() => {
    if (!data || data.kind !== "project" || isWorking(data) || refreshed.current === data) return;
    refreshed.current = data;
    afterRun(data);
  }, [afterRun, data]);
  return (
    <Shell title={t("pz-templates:run.title")} template={data?.template}>
      {error ? (
        <p role="alert">
          {(error as TPzError).message || t("pz-common:try_again")}{" "}
          <Button
            variant="secondary"
            size="sm"
            stretch="auto"
            label={t("common.retry")}
            onClick={() => void mutate()}
          />
        </p>
      ) : data ? (
        <RunResults run={data} done={(result) => void mutate(result, false)} />
      ) : (
        <p role="status">{t("pz-templates:run.loading")}</p>
      )}
    </Shell>
  );
}
