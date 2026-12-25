// SPDX-License-Identifier: AGPL-3.0-only

import { useTranslation } from "@plane/i18n";
import { useEffort, useEffortText } from "./use-effort";

/** The estimate or the logged time of an item in its row, with nothing for an item without. */
export function useEffortValue(issueId: string | undefined, which: "estimate" | "logged") {
  const { data } = useEffort(issueId);
  const say = useEffortText();
  const minutes = data?.[which];
  return data && minutes ? say(minutes, data.minutes_a_day) : null;
}

export function LoggedValue({ issueId }: { issueId: string }) {
  return <span className="tabular-nums">{useEffortValue(issueId, "logged")}</span>;
}

/** Beside the logged time in the section "Time": "of 8h", and in words when it is more. */
export function OfEstimate({ issueId, minutes }: { issueId: string; minutes: number }) {
  const { t } = useTranslation();
  const { data } = useEffort(issueId);
  const say = useEffortText();
  if (!data?.estimate) return null;
  const over = Math.round(minutes) - data.estimate;
  return (
    <>
      <span className="text-tertiary"> {t("pz-effort:of", { time: say(data.estimate, data.minutes_a_day) })}</span>
      {over > 0 && (
        <span className="text-danger-primary"> · {t("pz-effort:over", { time: say(over, data.minutes_a_day) })}</span>
      )}
    </>
  );
}
