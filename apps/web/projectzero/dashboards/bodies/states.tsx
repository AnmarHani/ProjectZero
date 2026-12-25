// SPDX-License-Identifier: AGPL-3.0-only

import { Button } from "@makeplane/propel/components/button";
import { Loader } from "@plane/blocks/skeleton";
import { useTranslation } from "@plane/i18n";
import { subjectOf } from "../editor/spec";
import { ownDays } from "../quick";
import type { TCard } from "../types";

/** In place of the numbers: why there are none, and a way to ask again when that can help. */
export function CardMessage({ text, retry }: { text: string; retry?: () => void }) {
  const { t } = useTranslation();
  return (
    <div className="flex size-full flex-wrap content-center items-center justify-center gap-2 text-center">
      <p className="text-body-xs-regular text-balance text-tertiary">{text}</p>
      {retry && <Button variant="secondary" size="sm" stretch="auto" label={t("common.retry")} onClick={retry} />}
    </div>
  );
}

const SAID = new Set([
  "finished_tasks",
  "new_tasks",
  "open_tasks",
  "late_tasks",
  "due_tasks",
  "blocked_tasks",
  "work_items",
  "new_requests",
  "open_requests",
  "resolved_requests",
  "requests",
  "pending_approvals",
  "approval_steps",
  "time_entries",
  "project_budgets",
  "service_targets",
  "request_ratings",
  "meetings",
  "availability",
  "form_answers",
]);

/** "No task was finished this week": what is missing, in the time that was asked about. */
export function EmptyMessage({ card, period }: { card: TCard; period: string }) {
  const { t } = useTranslation();
  const subject = subjectOf(card.spec);
  return (
    <CardMessage
      text={
        SAID.has(subject)
          ? t(`pz-dashboards:nothing.${subject}`, { period: ownDays(period) ? "own" : period || "any" })
          : t("pz-dashboards:card.nothing")
      }
    />
  );
}

const WIDTHS = ["92%", "74%", "61%", "43%", "28%"];

/** Grey shapes where the picture will be, so that nothing jumps when it arrives. */
export function CardSkeleton({ card }: { card: TCard }) {
  if (["number", "progress", "goal"].includes(card.kind))
    return (
      <Loader className="flex size-full items-center">
        <Loader.Item height="26px" width="42%" />
      </Loader>
    );
  if (card.kind === "pie" && card.spec.display !== "battery")
    return (
      <Loader className="flex size-full items-center justify-center">
        <div className="aspect-square h-4/5 overflow-hidden rounded-full">
          <Loader.Item height="100%" width="100%" />
        </div>
      </Loader>
    );
  if ((card.kind === "bar" && card.spec.display !== "ranked") || card.kind === "line")
    return (
      <Loader className="flex size-full items-end gap-3 pt-3">
        {["45%", "70%", "55%", "88%", "64%", "76%"].map((height) => (
          <div key={height} className="flex-1" style={{ height }}>
            <Loader.Item height="100%" width="100%" />
          </div>
        ))}
      </Loader>
    );
  return (
    <Loader className="flex size-full flex-col gap-3 overflow-hidden pt-1">
      {WIDTHS.map((width) => (
        <Loader.Item key={width} height="16px" width={width} />
      ))}
    </Loader>
  );
}
