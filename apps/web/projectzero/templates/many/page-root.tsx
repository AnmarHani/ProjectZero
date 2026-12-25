// Copyright (c) 2023-present Plane Software, Inc. and contributors
// SPDX-License-Identifier: AGPL-3.0-only
// See the LICENSE file for details.

import { useEffect, useRef, useState } from "react";
import { observer } from "mobx-react";
import { useNavigate, useParams } from "react-router";
import useSWR from "swr";
import { Button } from "@makeplane/propel/components/button";
import { SelectField } from "@makeplane/propel/components/select-field";
import { useTranslation } from "@plane/i18n";
import { ProjectSelect } from "@/components/dropdowns/project/project-select";
import { useUser } from "@/hooks/store/user";
import { useAccess } from "@/projectzero/store/use-access";
import { useProjectZero } from "@/projectzero/store/use-projectzero";
import { useTree } from "@/projectzero/places/use-tree";
import { templateService } from "../../services/template.service";
import type { TTemplateDetail, TPayload, TUse } from "../../services/template.service";
import type { TPzError } from "../../services/pz-api.service";
import { initialTemplateDestination, templateProjects, templateDestinations, templateTarget } from "../groups";
import { TemplatePlan } from "../plan-outline";
import { addRow, blank, cellsOf, limits, nonempty, remap, rowOf } from "./grid";
import type { Rows } from "./grid";
import { useWideScreen } from "./launch";
import { ManyTable } from "./many-table";
import { Shell } from "./shell";
import { useColumns } from "./use-columns";
import { useRowChecks } from "./use-row-checks";

type Published = TTemplateDetail & { payload: TPayload; version: NonNullable<TTemplateDetail["version"]> };
export function ManyPage({ id }: { id: string }) {
  const { t, currentLocale } = useTranslation();
  const { data: me } = useUser();
  const { templateRuns } = useProjectZero();
  const [opening] = useState(() => (templateRuns.opening?.id === id ? templateRuns.opening.body : undefined));
  useEffect(() => {
    if (templateRuns.opening?.id === id) templateRuns.opening = undefined;
  }, [templateRuns, id]);
  const wide = useWideScreen();
  const { data, error, mutate } = useSWR(
    wide ? ["pz-many-template", id, me?.id, currentLocale] : null,
    () => templateService.read(id),
    { refreshInterval: 30000 }
  );
  // EditRows pins the first publication it displays. A refresh must not unmount the grid.
  const first = data;
  const ready = first?.payload && first.version && data?.can.use && !data.hidden;
  return (
    <Shell title={t("pz-templates:many.action")} template={data && { id, label: data.name.label }}>
      {!wide ? (
        <p>{t("pz-templates:many.wider")}</p>
      ) : ready ? (
        <EditRows first={first as Published} latest={data as Published} opening={opening} />
      ) : error || first ? (
        <div role="alert">
          {t("pz-templates:use.could_not_read")}{" "}
          <Button
            variant="secondary"
            size="sm"
            stretch="auto"
            label={t("common.retry")}
            onClick={() => void mutate()}
          />
        </div>
      ) : (
        <div role="status" className="animate-pulse rounded-lg bg-layer-1 p-8">
          {t("pz-templates:editor.loading")}
        </div>
      )}
    </Shell>
  );
}

const EditRows = observer(function EditRows({
  first,
  latest,
  opening,
}: {
  first: Published;
  latest: Published;
  opening?: TUse;
}) {
  const [template, setTemplate] = useState(first);
  const { t } = useTranslation();
  const { workspaceSlug } = useParams();
  const navigate = useNavigate();
  const { projectsWithCreatePermissions } = useUser();
  const { tree } = useTree();
  const allowedProjects = templateProjects(template.kind, tree, projectsWithCreatePermissions);
  const { can } = useAccess();
  const isProject = template.kind === "project";
  const projectTarget = opening && !("project" in opening.target) ? opening.target : undefined;
  const made = projectTarget?.kind ?? template.payload.project?.kind ?? "project";
  const places = templateDestinations(tree, made, t("pz-templates:use.place_shared"));
  const [where, setWhere] = useState(() => initialTemplateDestination(projectTarget) ?? null);
  const place =
    places.find((option) => option.value === where)?.value ?? (!where && places.length === 1 ? places[0].value : null);
  const allowed = [...allowedProjects];
  const [choice, setChoice] = useState<string | null>(() =>
    opening && "project" in opening.target ? opening.target.project : null
  );
  const project = isProject
    ? null
    : choice
      ? allowed.includes(choice)
        ? choice
        : null
      : allowed.length === 1
        ? allowed[0]
        : null;
  const target = isProject ? (place ? templateTarget(place, made) : null) : project ? { project } : null;
  const columns = useColumns(template.payload, project);
  const newer = useColumns(latest.payload, project);
  const [rows, setRows] = useState<Rows>(() => [
    cellsOf(columns, opening?.rows[0]),
    blank(columns.length),
    blank(columns.length),
  ]);
  const [focused, setFocused] = useState(0);
  const [show, setShow] = useState(false);
  const [failure, setFailure] = useState("");
  const [busy, setBusy] = useState(false);
  const once = useRef<{ key: string; body: string } | null>(null);
  const active = useRef(false);
  const visibleColumns = columns.filter((column) => !column.hidden).length;
  const positions = rows.flatMap((row, i) => (nonempty(row, visibleColumns) ? [i] : []));
  const labels =
    opening?.create_labels &&
    opening.target &&
    "project" in opening.target &&
    !!project &&
    project === opening.target.project &&
    can("project.manage", { project });
  const body: TUse | null =
    target && positions.length
      ? {
          version: template.version.number,
          target,
          rows: positions.map((i) => rowOf(columns, rows[i])),
          ...(labels && { create_labels: true }),
        }
      : null;
  const { checks, ready, loading, error, plan, retry } = useRowChecks(
    template.id,
    body,
    positions,
    show ? focused : null
  );
  const items = Object.values(checks).reduce((sum, one) => sum + (one.ok ? (one.counts?.items ?? 0) : 0), 0);
  const mistakes = Object.values(checks).reduce(
    (sum, one) => sum + new Set(one.problems.map((problem) => problem.at)).size,
    0
  );
  const limit = limits[template.kind];
  const create = async () => {
    if (!ready || !body || busy || active.current) return;
    active.current = true;
    setBusy(true);
    setFailure("");
    const sent = JSON.stringify(body);
    if (once.current?.body !== sent) once.current = { body: sent, key: crypto.randomUUID() };
    try {
      const run = await templateService.runMany(template.id, body, once.current.key);
      void navigate(`/${workspaceSlug}/templates/runs/${run.id}`, { replace: true });
    } catch (err) {
      setFailure((err as TPzError).message || t("pz-common:try_again"));
      void retry();
    } finally {
      active.current = false;
      setBusy(false);
    }
  };
  return (
    <>
      <div className="flex flex-wrap items-center justify-between gap-3">
        <p className="text-body-sm-regular text-secondary">{t(`pz-templates:many.intro.${template.kind}`)}</p>
        <div className="flex items-center gap-3">
          <span className="text-body-sm-medium whitespace-nowrap text-primary">
            {t("pz-templates:version.number", { number: template.version.number })}
          </span>
          {isProject ? (
            <SelectField
              size="md"
              disabled={busy}
              value={place}
              options={places}
              label={t("pz-templates:use.place")}
              placeholder={t("pz-templates:use.choose_place")}
              onValueChange={(value) => setWhere(value || null)}
            />
          ) : (
            <ProjectSelect
              value={project}
              onChange={setChoice}
              filterOption={(id) => allowed.includes(id)}
              placeholder={t("pz-templates:use.choose_project")}
              variant="select-lg"
              disabled={busy}
            />
          )}
        </div>
      </div>
      {latest.version.number > template.version.number && (
        <div role="status" className="flex items-center gap-3 bg-layer-1 p-3 text-body-sm-regular">
          {t("pz-templates:many.newer", { n: latest.version.number, old: template.version.number })}
          <Button
            size="sm"
            variant="secondary"
            stretch="auto"
            disabled={busy}
            label={t("pz-templates:many.switch", { n: latest.version.number })}
            onClick={() => {
              setRows(remap(rows, columns, newer));
              setTemplate(latest);
            }}
          />
        </div>
      )}
      {!columns.length ? (
        <p>{t("pz-templates:many.no_questions")}</p>
      ) : (
        <div className="flex min-h-0 flex-1 items-start gap-4">
          <div className="flex h-full min-w-0 flex-1 flex-col gap-2">
            <ManyTable
              columns={columns}
              rows={rows}
              onChange={(next) => {
                setRows(next);
                setFailure("");
              }}
              checks={checks}
              limit={limit}
              onFocusRow={setFocused}
              disabled={busy}
            />
            <div>
              <Button
                variant="ghost"
                size="md"
                stretch="auto"
                disabled={busy || rows.length >= limit}
                label={t("pz-templates:many.add")}
                onClick={() => setRows(addRow(rows, columns.length))}
              />
            </div>
          </div>
          {show && (
            <aside className="h-full w-1/3 overflow-auto rounded-lg border border-subtle bg-layer-1 p-4">
              <h2 className="mb-3 text-body-sm-medium">{t("pz-templates:many.preview", { n: focused + 1 })}</h2>
              {plan ? (
                <>
                  <TemplatePlan
                    projectId={project}
                    plan={plan}
                    payload={template.payload}
                    values={body?.rows[positions.indexOf(focused)]?.values}
                  />
                  {[...new Set(plan.left_out.map((item) => item.why))].map((why) => (
                    <p key={why} className="mt-1 text-body-xs-regular text-secondary">
                      {why}
                    </p>
                  ))}
                </>
              ) : loading ? (
                t("pz-templates:use.planning")
              ) : (
                t("pz-templates:use.nothing")
              )}
            </aside>
          )}
        </div>
      )}
      {(failure || error) && (
        <p role="alert" className="text-body-sm-regular text-danger-primary">
          {failure || (error as TPzError).message || t("pz-common:try_again")}{" "}
          <Button variant="secondary" size="sm" stretch="auto" label={t("common.retry")} onClick={() => void retry()} />
        </p>
      )}
      {/* The corner at the end belongs to the assistant's button. */}
      <footer className="flex shrink-0 flex-wrap items-center justify-end gap-3 border-t border-subtle pe-10 pt-4">
        <p role="status" className="me-auto text-body-sm-regular text-secondary">
          {!target
            ? t(isProject ? "pz-templates:use.pick_place" : "pz-templates:use.pick_project")
            : loading
              ? t("pz-templates:use.planning")
              : t("pz-templates:many.summary", { rows: positions.length, items, cells: mistakes })}
        </p>
        <Button
          variant="secondary"
          size="md"
          stretch="auto"
          label={show ? t("pz-templates:many.close_preview") : t("pz-templates:many.preview", { n: focused + 1 })}
          disabled={!show && (!target || !positions.includes(focused))}
          onClick={() => setShow(!show)}
        />
        <Button
          variant="primary"
          size="md"
          stretch="auto"
          label={t("pz-templates:many.create", { rows: positions.length })}
          loading={busy}
          disabled={!ready || busy}
          onClick={() => void create()}
        />
      </footer>
    </>
  );
});
