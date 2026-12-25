// SPDX-License-Identifier: AGPL-3.0-only

import { useMemo } from "react";
import useSWR from "swr";
import { Button } from "@makeplane/propel/components/button";
import { Loader } from "@plane/blocks/skeleton";
import { useTranslation } from "@plane/i18n";
import { useUser } from "@/hooks/store/user";
import { useEffortText, useMinutesADay } from "@/projectzero/effort/use-effort";
import { addDays, hoursText } from "./plan";
import { TaskRow } from "./task-row";
import { workloadService } from "./workload.service";
import type { TTask } from "./workload.service";

type Props = {
  person: string;
  date: string;
  /** How many days the cell holds. */
  days: number;
  onMove: (task: TTask) => void;
};

/** The work behind one cell, the longest first. */
export function CellTasks({ person, date, days, onMove }: Props) {
  const { t, currentLocale } = useTranslation();
  const { data: user } = useUser();
  const say = useEffortText();
  const day = useMinutesADay();
  const from = useMemo(() => ({ person, date }), [person, date]);
  const { data, error, mutate } = useSWR(user ? ["pz-workload", user.id, "cell", person, date, days] : null, () =>
    workloadService.cell(person, { from: date, to: addDays(date, days - 1) })
  );
  if (error)
    return (
      <p role="alert" className="flex items-center gap-2 text-body-xs-regular text-secondary">
        {t("pz-workload:not_loaded")}
        <Button variant="secondary" size="sm" stretch="auto" label={t("common.retry")} onClick={() => void mutate()} />
      </p>
    );
  if (!data || !day)
    return (
      <Loader>
        <Loader.Item height="36px" />
      </Loader>
    );
  const hours = (minutes: number) => t("pz-workload:hours", { hours: hoursText(minutes, currentLocale) });
  return (
    <ul className="flex flex-col gap-1">
      {data.tasks.map((task) => (
        <TaskRow key={task.id} task={task} from={from}>
          {!!task.estimate && (
            <span className="text-secondary">
              {t("pz-effort:logged_of", { logged: say(task.logged, day), estimate: say(task.estimate, day) })}
            </span>
          )}
          <span className="text-body-xs-medium text-primary tabular-nums">{hours(task.minutes)}</span>
          {task.can_change && (
            <Button
              variant="ghost"
              size="sm"
              stretch="auto"
              label={t("pz-workload:move.open")}
              aria-label={t("pz-workload:move.open_named", { name: task.name })}
              onClick={() => onMove(task)}
            />
          )}
        </TaskRow>
      ))}
      {data.other > 0 && (
        <li className="flex justify-between gap-3 rounded-md border border-subtle bg-layer-1 px-3 py-2 text-body-xs-regular text-secondary">
          {t("pz-workload:other")}
          <span className="text-body-xs-medium tabular-nums">{hours(data.other)}</span>
        </li>
      )}
    </ul>
  );
}
