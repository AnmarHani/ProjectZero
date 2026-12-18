// SPDX-License-Identifier: AGPL-3.0-only

import { useTranslation } from "@plane/i18n";
import { renderFormattedDate } from "@plane/utils";
import type { TPlan, TPlannedItem, TPlanProblem } from "@/orgdesk/services/template.service";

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
  if (from && to) return t("od-templates:use.dates", { start: from, due: to });
  if (from) return t("od-templates:use.starts", { date: from });
  if (to) return t("od-templates:use.due", { date: to });
  return "";
}

type Props = { plan: TPlan };

/** What the server would make with these values: the work items in their order, with their dates and people. */
export function PlanOutline({ plan }: Props) {
  const { t, currentLocale } = useTranslation();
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
            <li className="text-body-sm-medium text-primary">
              <bdi>{plan.project.name}</bdi>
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
      {plan.items.length > 0 ? (
        <ol className="flex flex-col gap-2" aria-label={t("od-templates:use.plan")}>
          {plan.items.map((item) => {
            const problems = problemsOf(`item:${item.n}`);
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
                      item.assignees.length > 0 ? names(item.assignees) : t("od-templates:use.nobody"),
                      ...item.labels.map((label) =>
                        label.create ? t("od-templates:use.new_label", { name: label.name }) : label.name
                      ),
                    ]
                      .filter(Boolean)
                      .join(" · ")}
                  </span>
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
          <p className="text-body-sm-regular text-tertiary">{t("od-templates:use.nothing")}</p>
        )
      )}
      <p className="text-body-xs-regular text-tertiary">
        {t("od-templates:use.counts", {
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
      {plan.adds_members.length > 0 && (
        <p className="text-body-xs-regular text-secondary">
          {t("od-templates:use.adds_members", {
            count: plan.adds_members.length,
            names: names(plan.adds_members),
          })}
        </p>
      )}
    </div>
  );
}
