// Copyright (c) 2023-present Plane Software, Inc. and contributors
// SPDX-License-Identifier: AGPL-3.0-only
// See the LICENSE file for details.

import { useState } from "react";
import { observer } from "mobx-react";
import useSWR from "swr";
import { Button } from "@makeplane/propel/components/button";
import { setToast } from "@plane/blocks/toast";
import { useTranslation } from "@plane/i18n";
import { SettingsHeading } from "@/components/settings/heading";
import { displayValue } from "@/projectzero/fields/format";
import { isolated } from "@/projectzero/i18n/label";
import { budgetService } from "@/projectzero/services/budget.service";
import type { TBudgetChange, TProjectBudget } from "@/projectzero/services/budget.service";
import type { TPzError } from "@/projectzero/services/pz-api.service";
import { useAccess } from "@/projectzero/store/use-access";
import { BudgetEditor } from "./editor";
import { budgetAccess } from "./values";
import type { TEdit } from "./values";

/** Project settings and access to financial information are separate permissions. */
export const ProjectZeroProjectBudget = observer(function ProjectZeroProjectBudget({
  projectId,
}: {
  projectId: string;
}) {
  const { me } = useAccess();
  const access = budgetAccess(me?.permissions.projects[projectId]);
  if (!me || !access.read) return null;
  return <Budget key={me.id} project={projectId} user={me.id} manage={access.manage} />;
});

const lostAccess = (error: TPzError) => ["not_found", "forbidden"].includes(error.code);

function Budget({ project, user, manage }: { project: string; user: string; manage: boolean }) {
  const { t, currentLocale } = useTranslation();
  const { data, error, mutate } = useSWR<TProjectBudget, TPzError>(
    ["pz-budget", user, project, currentLocale, manage],
    () => budgetService.load(project),
    { shouldRetryOnError: false, keepPreviousData: false }
  );
  const [edit, setEdit] = useState<TEdit | null>(null);
  if (error) {
    if (lostAccess(error)) return null;
    return (
      <div className="mt-8 flex flex-wrap items-center gap-2">
        <p role="alert" className="text-body-xs-regular text-danger-primary">
          {error.message || t("pz-budget:load_error")}
        </p>
        <Button variant="secondary" size="sm" stretch="auto" label={t("common.retry")} onClick={() => void mutate()} />
      </div>
    );
  }
  if (!data) return null;
  const canEdit = manage && data.can_manage;
  const money = (text: string) =>
    displayValue({ type: "money", options: [], config: { currency: data.currency } }, text, currentLocale, "UTC");
  const date = (text: string) => displayValue({ type: "date", options: [], config: {} }, text, currentLocale, "UTC");
  const over = data.remaining?.startsWith("-");
  const open = (next: TEdit, label: string, detail?: string) =>
    canEdit && (
      <Button
        type="button"
        variant="secondary"
        size="sm"
        stretch="auto"
        label={label}
        aria-label={detail ? `${label} · ${detail}` : label}
        onClick={() => setEdit(next)}
      />
    );
  const save = async (change: TBudgetChange) => {
    try {
      const updated = await budgetService.save(project, change);
      await mutate(updated, false);
      setEdit(null);
      setToast({ type: "success", title: t("pz-budget:saved") });
    } catch (problem) {
      if (lostAccess(problem as TPzError)) {
        setEdit(null);
        await mutate(undefined, { revalidate: true });
      }
      throw problem;
    }
  };

  return (
    <section
      aria-label={t("pz-budget:title")}
      className="mt-8 flex min-w-0 flex-col gap-3 text-body-xs-regular text-secondary"
    >
      <SettingsHeading
        variant="h6"
        title={t("pz-budget:title")}
        description={data.amount === null ? t("pz-budget:empty") : undefined}
        control={open({ kind: "budget" }, t(data.amount === null ? "pz-budget:set" : "pz-budget:edit"))}
      />
      {data.amount !== null && data.remaining !== null && (
        <>
          <dl className="flex flex-wrap gap-x-8 gap-y-3">
            <div>
              <dt>{t("pz-budget:planned")}</dt>
              <dd className="text-body-sm-medium text-primary">
                <bdi>{money(data.amount)}</bdi>
              </dd>
            </div>
            <div>
              <dt>{t("pz-budget:spent")}</dt>
              <dd className="text-body-sm-medium text-primary">
                <bdi>{money(data.spent)}</bdi>
              </dd>
            </div>
            <div>
              <dt>{t(over ? "pz-budget:over" : "pz-budget:remaining")}</dt>
              <dd className={over ? "text-body-sm-medium text-danger-primary" : "text-body-sm-medium text-primary"}>
                <bdi>{money(data.remaining.replace(/^-/, ""))}</bdi>
              </dd>
            </div>
          </dl>
          {data.unpriced_entries > 0 && (
            <p role="status">{t("pz-budget:unpriced", { count: data.unpriced_entries })}</p>
          )}
          <details>
            <summary className="cursor-pointer py-1 text-body-sm-medium text-primary">{t("pz-budget:details")}</summary>
            <div className="mt-3 flex flex-col gap-5">
              <div>
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <h4 className="text-body-sm-medium text-primary">
                    {t("pz-budget:expenses")} · <bdi>{money(data.expense_total)}</bdi>
                  </h4>
                  {open({ kind: "expense" }, t("pz-budget:add_expense"))}
                </div>
                <ul className="mt-1 divide-y divide-subtle">
                  {data.expenses.map((entry) => (
                    <li key={entry.id} className="flex flex-wrap items-center gap-2 py-2">
                      <time dateTime={entry.spent_on}>{date(entry.spent_on)}</time>
                      <bdi className="min-w-0 flex-1 basis-32 break-words">{entry.note}</bdi>
                      <bdi className="text-primary">{money(entry.amount)}</bdi>
                      {open(
                        { kind: "expense", entry },
                        t("pz-budget:edit_expense"),
                        [date(entry.spent_on), money(entry.amount), entry.note]
                          .filter(Boolean)
                          .map(isolated)
                          .join(" · ")
                      )}
                    </li>
                  ))}
                </ul>
              </div>
              <div>
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <h4 className="text-body-sm-medium text-primary">
                    {t("pz-budget:time")} · <bdi>{money(data.labor_total)}</bdi>
                  </h4>
                  {data.people.length > 0 && open({ kind: "rate" }, t("pz-budget:add_rate"))}
                </div>
                {canEdit && !data.people.length && <p>{t("pz-budget:no_people")}</p>}
                <ul className="mt-1 divide-y divide-subtle">
                  {data.rates.map((entry) => (
                    <li key={entry.id} className="flex flex-wrap items-center gap-2 py-2">
                      <div className="me-auto min-w-0 break-words">
                        <bdi className="block text-primary">{entry.display_name}</bdi>
                        <time dateTime={entry.starts_on}>
                          {t("pz-budget:from", { day: isolated(date(entry.starts_on)) })}
                        </time>
                      </div>
                      <bdi>{t("pz-budget:per_hour", { amount: isolated(money(entry.amount)) })}</bdi>
                      {entry.starts_on > data.today &&
                        data.people.some((person) => person.id === entry.user_id) &&
                        open(
                          { kind: "rate", entry },
                          t("pz-budget:edit_rate"),
                          [entry.display_name, date(entry.starts_on)].map(isolated).join(" · ")
                        )}
                    </li>
                  ))}
                </ul>
              </div>
            </div>
          </details>
        </>
      )}
      {canEdit && edit && <BudgetEditor budget={data} edit={edit} onClose={() => setEdit(null)} onSave={save} />}
    </section>
  );
}
