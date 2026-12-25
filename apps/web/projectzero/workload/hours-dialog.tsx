// SPDX-License-Identifier: AGPL-3.0-only

import { useState } from "react";
import type { FormEvent } from "react";
import useSWR from "swr";
import { Button } from "@makeplane/propel/components/button";
import {
  Dialog,
  DialogActions,
  DialogBody,
  DialogContent,
  DialogDescription,
  DialogHeader,
  DialogHeading,
  DialogMain,
  DialogTitle,
} from "@makeplane/propel/components/dialog";
import { InputField } from "@makeplane/propel/components/input-field";
import { useTranslation } from "@plane/i18n";
import { DayField } from "@/projectzero/components/day-field";
import { isolated } from "@/projectzero/i18n/label";
import type { TPzError } from "@/projectzero/services/pz-api.service";
import { refreshTime } from "@/projectzero/time/refresh";
import { dayLabel, hoursText } from "./plan";
import { workloadService } from "./workload.service";
import type { TPerson } from "./workload.service";

type Props = { person: TPerson["person"]; today: string; minutesAWeek: number; onClose: () => void };

/** The hours a week of one person from a day on, for whoever manages the people of the organization or department. */
export function HoursDialog({ person, today, minutesAWeek, onClose }: Props) {
  const { t, currentLocale } = useTranslation();
  const { data } = useSWR(["pz-workload", "hours", person.id], () => workloadService.hours(person.id));
  const [hours, setHours] = useState("");
  const [day, setDay] = useState(today);
  const [busy, setBusy] = useState(false);
  const [problem, setProblem] = useState("");
  const usual = hoursText(minutesAWeek, currentLocale);
  const isWrong = !!hours.trim() && !(Number(hours) >= 0 && Number(hours) <= 168);

  const submit = async (event: FormEvent) => {
    event.preventDefault();
    if (isWrong || !day) return;
    setBusy(true);
    setProblem("");
    try {
      await workloadService.setHours(person.id, hours.trim() || null, day);
      await refreshTime();
      onClose();
    } catch (error) {
      setProblem((error as TPzError).message || t("pz-common:try_again"));
      setBusy(false);
    }
  };

  return (
    <Dialog open onOpenChange={(open) => !open && !busy && onClose()}>
      <DialogContent size="sm">
        <form noValidate className="contents" onSubmit={(event) => void submit(event)}>
          <DialogMain>
            <DialogHeader>
              <DialogHeading>
                <DialogTitle>{t("pz-workload:own_hours.title", { name: isolated(person.display_name) })}</DialogTitle>
                <DialogDescription>{t("pz-workload:own_hours.about")}</DialogDescription>
              </DialogHeading>
            </DialogHeader>
            <DialogBody>
              <div className="flex flex-col gap-4 pb-2">
                <InputField
                  size="lg"
                  orientation="vertical"
                  inputMode="decimal"
                  label={t("pz-workload:own_hours.hours")}
                  hint={t("pz-workload:own_hours.hint", { hours: usual })}
                  error={isWrong ? t("pz-workload:own_hours.wrong") : undefined}
                  placeholder={usual}
                  value={hours}
                  disabled={busy}
                  onChange={(event) => setHours(event.target.value)}
                />
                <DayField
                  required
                  label={t("pz-workload:own_hours.from")}
                  value={day}
                  onChange={setDay}
                  disabled={busy}
                />
                {!!data?.rows.length && (
                  <ul className="flex flex-col divide-y divide-subtle border-t border-subtle text-body-xs-regular">
                    {data.rows.map((row) => (
                      <li key={row.starts_on} className="flex justify-between gap-3 py-2">
                        <span className="text-secondary">
                          {t("pz-workload:own_hours.since", { day: dayLabel(row.starts_on, currentLocale) })}
                        </span>
                        {row.hours_per_week === null
                          ? t("pz-workload:own_hours.usual")
                          : t("pz-workload:hours", { hours: hoursText(row.hours_per_week * 60, currentLocale) })}
                      </li>
                    ))}
                  </ul>
                )}
                {problem && (
                  <p role="alert" className="text-body-sm-regular text-danger-primary">
                    {problem}
                  </p>
                )}
              </div>
            </DialogBody>
          </DialogMain>
          <DialogActions>
            <Button
              label={t("common.cancel")}
              size="md"
              variant="secondary"
              stretch="auto"
              disabled={busy}
              onClick={onClose}
            />
            <Button
              type="submit"
              label={t("common.save_changes")}
              size="md"
              variant="primary"
              stretch="auto"
              loading={busy}
            />
          </DialogActions>
        </form>
      </DialogContent>
    </Dialog>
  );
}
