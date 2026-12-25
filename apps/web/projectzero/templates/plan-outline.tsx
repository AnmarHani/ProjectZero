// SPDX-License-Identifier: AGPL-3.0-only

import { useFields } from "@/projectzero/fields/use-fields";
import { useUser } from "@/hooks/store/user";
import { PlanFields } from "./fields/plan-fields";
import { PlanGantt } from "./plan-gantt";
import { useTranslation } from "@plane/i18n";
import { renderFormattedDate } from "@plane/utils";
import { label as translated, isolated } from "@/projectzero/i18n/label";
import { itemsOf } from "./draft";
import { missingAnswers, emptyInputs } from "./use/values";
import { projectPlanPeople } from "./project-plan";
import type { TPayload, TPlan, TPlannedItem, TPlanProblem } from "@/projectzero/services/template.service";

/** A problem that belongs to no value the person fills in, so the plan is where it is read. */
export const isOfPlan = ({ at }: TPlanProblem) =>
  !at.startsWith("var:") && at !== "start" && !at.startsWith("project.");

const depthOf = (item: TPlannedItem, byNumber: Map<number, TPlannedItem>) => {
  let depth = 0;
  for (let parent = item.parent; parent !== null && depth < 10; parent = byNumber.get(parent)?.parent ?? null)
    depth += 1;
  return depth;
};

type TSay = (key: string, params?: Record<string, unknown>) => string;

function whenOf(t: TSay, start: string | null, due: string | null): string {
  const [from, to] = [start && renderFormattedDate(start), due && renderFormattedDate(due)];
  if (from && to) return t("pz-templates:use.dates", { start: from, due: to });
  if (from) return t("pz-templates:use.starts", { date: from });
  if (to) return t("pz-templates:use.due", { date: to });
  return "";
}

type Props = {
  projectId?: string | null;
  plan: TPlan;
  view?: "list" | "timeline";
  payload?: TPayload;
  values?: Record<string, unknown>;
};

/** What the server would make with these values: the work items in their order, with their dates and people. */
export function TemplatePlan({ projectId, plan, payload, values = {}, view = "list" }: Props) {
  const { data: viewer } = useUser();
  const hasFields = plan.items.some((item) => Object.keys(item.fields ?? {}).length > 0);
  const { fields, error } = useFields(projectId && hasFields ? { project: projectId } : null);
  const source = new Map((payload ? itemsOf(payload) : []).map((item) => [item.n, item]));
  const empty = missingAnswers(payload?.variables ?? [], values);
  const { t, currentLocale } = useTranslation();
  const { lead, editors } = projectPlanPeople(plan, viewer);
  const names = (people: { display_name: string }[]) =>
    new Intl.ListFormat(currentLocale, { type: "unit" }).format(people.map(({ display_name }) => display_name));
  const byNumber = new Map(plan.items.map((item) => [item.n, item]));
  const problemsOf = (at: string) =>
    plan.problems.filter((problem) => problem.at === at || problem.at.startsWith(`${at}.`));
  const general = plan.problems.filter(
    (problem) => isOfPlan(problem) && !problem.at.startsWith("item:") && !problem.at.startsWith("cycle:")
  );

  return (
    <div className="flex flex-col gap-3">
      {(plan.project || plan.cycles.length > 0) && (
        <ul className="flex flex-col gap-2">
          {plan.project && (
            <li className="flex flex-col gap-1 text-body-sm-medium text-primary">
              <bdi>{plan.project.name}</bdi>
              <dl className="flex flex-wrap gap-x-4 gap-y-1 text-body-xs-regular text-secondary">
                {plan.project.identifier && (
                  <div className="flex gap-1.5">
                    <dt className="text-tertiary">{t("pz-templates:many.project_code")}</dt>
                    <dd>
                      <bdi dir="ltr">{plan.project.identifier}</bdi>
                    </dd>
                  </div>
                )}
                <div className="flex gap-1.5">
                  <dt className="text-tertiary">{t("pz-templates:many.lead")}</dt>
                  <dd>
                    <bdi>{lead ?? t("pz-templates:use.project_lead_empty")}</bdi>
                  </dd>
                </div>
              </dl>
            </li>
          )}
          {plan.cycles.map((cycle) => (
            <li key={cycle.n} className="flex flex-col">
              <bdi className="text-body-sm-medium text-primary">{cycle.name}</bdi>
              <span className="text-body-xs-regular text-tertiary">{whenOf(t, cycle.start, cycle.end)}</span>
              {problemsOf(`cycle:${cycle.n}`).map((problem) => (
                <span key={problem.at + problem.code} className="text-body-xs-regular text-danger-primary">
                  {problem.message}
                </span>
              ))}
            </li>
          ))}
        </ul>
      )}
      {(plan.items.length > 0 || plan.cycles.length > 0) && <PlanGantt plan={plan} expanded={view === "timeline"} />}
      {plan.items.length > 0 ? (
        <ol className="flex flex-col gap-2" aria-label={t("pz-templates:use.plan")}>
          {plan.items.map((item) => {
            const problems = problemsOf(`item:${item.n}`);
            const reason = emptyInputs(item, source.get(item.n), empty);
            return (
              <li
                key={item.n}
                className="flex gap-2"
                style={{ paddingInlineStart: `${depthOf(item, byNumber) * 1.25}rem` }}
              >
                <span className="w-5 shrink-0 text-end text-body-xs-regular text-placeholder tabular-nums">
                  {item.n}
                </span>
                <div className="flex min-w-0 flex-col">
                  <bdi className="text-body-sm-regular break-words text-primary">{item.title}</bdi>
                  <span className="text-body-xs-regular text-tertiary">
                    {[
                      whenOf(t, item.start, item.due),
                      reason.date &&
                        t("pz-templates:use.empty_date", {
                          name: isolated(translated(reason.date.name, currentLocale)),
                        }),
                      item.assignees.length > 0
                        ? names(item.assignees)
                        : reason.person
                          ? t("pz-templates:use.empty_person", {
                              name: isolated(translated(reason.person.name, currentLocale)),
                            })
                          : t("pz-templates:use.nobody"),
                      ...item.labels.map((label) =>
                        label.create ? t("pz-templates:use.new_label", { name: label.name }) : label.name
                      ),
                    ]
                      .filter(Boolean)
                      .join(" · ")}
                  </span>
                  <PlanFields item={item} fields={error ? [] : fields} />
                  {problems.map((problem) => (
                    <span key={problem.at + problem.code} className="text-body-xs-regular text-danger-primary">
                      {problem.message}
                    </span>
                  ))}
                </div>
              </li>
            );
          })}
        </ol>
      ) : (
        !plan.project &&
        plan.cycles.length === 0 && (
          <p className="text-body-sm-regular text-tertiary">{t("pz-templates:use.nothing")}</p>
        )
      )}
      <p className="text-body-xs-regular text-tertiary">
        {t("pz-templates:use.counts", {
          items: plan.counts.items,
          cycles: plan.counts.cycles,
          modules: plan.counts.modules,
        })}
      </p>
      {general.map((problem) => (
        <p key={problem.at + problem.code} className="text-body-xs-regular text-danger-primary">
          {problem.message}
        </p>
      ))}
      {editors.length > 0 && (
        <p className="text-body-xs-regular text-secondary">
          {t("pz-templates:use.adds_members", {
            count: editors.length,
            names: names(editors),
          })}
        </p>
      )}
    </div>
  );
}

export const PlanOutline = TemplatePlan;
