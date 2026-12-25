// SPDX-License-Identifier: AGPL-3.0-only

import { useId, useState } from "react";
import useSWR from "swr";
import { Button } from "@makeplane/propel/components/button";
import { useTranslation } from "@plane/i18n";
import { useUser } from "@/hooks/store/user";
import { EffortInput } from "@/projectzero/effort/effort-input";
import { Pages } from "./pages";
import { TaskRow } from "./task-row";
import { workloadService } from "./workload.service";
import type { TTask } from "./workload.service";

type Props = { what: "estimate" | "dates"; place: string; onPlan: (task: TTask) => void };

/** Work that no cell can show, with what it needs to be shown right beside it. Nothing when there is none. */
export function Missing({ what, place, onPlan }: Props) {
  const { t } = useTranslation();
  const { data: user } = useUser();
  const headingId = useId();
  const [page, setPage] = useState(0);
  const { data, error, mutate } = useSWR(
    user ? ["pz-workload", user.id, what, place, page] : null,
    () => workloadService.missing(what, { place, page }),
    { keepPreviousData: true }
  );
  if (!error && !data?.count) return null;
  return (
    <section aria-labelledby={headingId} className="flex flex-col gap-2">
      <h2 id={headingId} className="text-body-sm-medium text-primary">
        {t(`pz-workload:missing.${what}`)} {data && <span className="text-tertiary">{data.count}</span>}
      </h2>
      {error ? (
        <p role="alert" className="flex items-center gap-2 text-body-xs-regular text-secondary">
          {t("pz-workload:not_loaded")}
          <Button
            variant="secondary"
            size="sm"
            stretch="auto"
            label={t("common.retry")}
            onClick={() => void mutate()}
          />
        </p>
      ) : (
        <>
          <p className="text-body-xs-regular text-secondary">{t(`pz-workload:missing.${what}_about`)}</p>
          <ul className="flex flex-col gap-1">
            {data?.tasks.map((task) => (
              <TaskRow key={task.id} task={task}>
                {what === "estimate" ? (
                  <div className="w-36">
                    <EffortInput issueId={task.id} compact disabled={!task.can_change} />
                  </div>
                ) : (
                  task.can_change && (
                    <Button
                      variant="ghost"
                      size="sm"
                      stretch="auto"
                      label={t("pz-workload:move.dates")}
                      aria-label={t("pz-workload:move.dates_named", { name: task.name })}
                      onClick={() => onPlan(task)}
                    />
                  )
                )}
              </TaskRow>
            ))}
          </ul>
          <Pages page={page} hasNext={!!data?.next} onChange={setPage} />
        </>
      )}
    </section>
  );
}
