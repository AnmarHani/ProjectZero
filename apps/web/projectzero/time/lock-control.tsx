// SPDX-License-Identifier: AGPL-3.0-only

import { useId, useState } from "react";
import type { FormEvent } from "react";
import useSWR from "swr";
import { Button } from "@makeplane/propel/components/button";
import { setToast } from "@plane/blocks/toast";
import { useTranslation } from "@plane/i18n";
import type { TFormQuestion } from "@/projectzero/components/forms/types";
import { DateInput } from "@/projectzero/fields/inputs/date-time";
import { dayText } from "@/projectzero/meetings/times";
import type { TPzError } from "@/projectzero/services/pz-api.service";
import { TIME_KEYS, timeService } from "@/projectzero/services/time.service";
import { refreshTime } from "./refresh";

const dayQuestion = (id: string, label: string): TFormQuestion => ({
  field_id: id,
  type: "date",
  label: { en: label, ar: label },
  help: { en: "", ar: "" },
  required: true,
  options: [],
});

/**
 * The project's locked period, under its switch "Time tracking". A manager locks the time up to a past
 * day, so that nobody adds, changes or deletes time on or before it, and moves the day back or unlocks to correct
 * it. Every change is in the audit log.
 */
export function ProjectZeroTimeLock({ projectId }: { projectId: string }) {
  const { t, currentLocale } = useTranslation();
  const formId = useId();
  const read = useSWR(TIME_KEYS.lock(projectId), () => timeService.lock(projectId), { revalidateOnFocus: false });
  const [editing, setEditing] = useState(false);
  const [day, setDay] = useState("");
  const [problem, setProblem] = useState("");
  const [saving, setSaving] = useState(false);

  if (!read.data) return null;
  const { locked_until: until, can_manage: canManage } = read.data;

  const save = async (next: string | null) => {
    setSaving(true);
    setProblem("");
    try {
      const saved = await timeService.setLock(projectId, next);
      await read.mutate(saved, { revalidate: false });
      setEditing(false);
      setToast({
        type: "success",
        title: saved.locked_until
          ? t("pz-time:lock.saved", { date: dayText(`${saved.locked_until}T00:00:00Z`, currentLocale, "UTC") })
          : t("pz-time:lock.unlocked"),
      });
      void refreshTime();
    } catch (error) {
      const { code, message, details } = error as TPzError;
      const fields = (code === "invalid_time" ? details.fields : null) as Record<string, string[]> | null;
      const first = fields?.locked_until?.[0];
      if (first) setProblem(t(`pz-time:error.${first}`));
      else setToast({ type: "error", title: message || t("pz-common:try_again") });
    } finally {
      setSaving(false);
    }
  };

  const submit = (event: FormEvent) => {
    event.preventDefault();
    if (!day) setProblem(t("pz-time:error.no_day"));
    else void save(day);
  };

  const state = until
    ? t("pz-time:lock.locked", { date: dayText(`${until}T00:00:00Z`, currentLocale, "UTC") })
    : t("pz-time:lock.open");

  if (editing)
    return (
      <form noValidate onSubmit={submit} className="flex flex-col gap-3">
        <p className="text-body-xs-regular text-secondary">{t("pz-time:lock.about")}</p>
        <div className="max-w-64">
          <DateInput
            compact={false}
            language={currentLocale}
            disabled={saving}
            id={`${formId}-day`}
            label={t("pz-time:lock.day")}
            field={dayQuestion(`${formId}-day`, t("pz-time:lock.day"))}
            value={day}
            onChange={(value) => setDay(typeof value === "string" ? value : "")}
            error={problem || undefined}
          />
        </div>
        <div className="flex flex-wrap gap-2">
          <Button
            variant="secondary"
            size="sm"
            stretch="auto"
            label={t("common.cancel")}
            disabled={saving}
            onClick={() => setEditing(false)}
          />
          <Button
            variant="primary"
            size="sm"
            stretch="auto"
            type="submit"
            label={t("pz-time:lock.save")}
            loading={saving}
          />
        </div>
      </form>
    );

  return (
    <div className="flex flex-wrap items-center justify-between gap-3">
      <div className="flex min-w-0 flex-col gap-0.5">
        <span className="text-body-sm-medium text-primary">{t("pz-time:lock.title")}</span>
        <span className="text-body-xs-regular text-secondary">{state}</span>
      </div>
      {canManage && (
        <div className="flex flex-wrap gap-2">
          {until && (
            <Button
              variant="secondary"
              size="sm"
              stretch="auto"
              label={t("pz-time:lock.unlock")}
              loading={saving}
              onClick={() => void save(null)}
            />
          )}
          <Button
            variant="secondary"
            size="sm"
            stretch="auto"
            label={until ? t("pz-time:lock.change") : t("pz-time:lock.lock")}
            disabled={saving}
            onClick={() => {
              setDay(until ?? "");
              setProblem("");
              setEditing(true);
            }}
          />
        </div>
      )}
    </div>
  );
}
