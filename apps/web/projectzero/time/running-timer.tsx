// SPDX-License-Identifier: AGPL-3.0-only

import { useState } from "react";
import { observer } from "mobx-react";
import useSWR from "swr";
import {
  Dialog,
  DialogBody,
  DialogContent,
  DialogDescription,
  DialogHeader,
  DialogHeading,
  DialogMain,
  DialogTitle,
} from "@makeplane/propel/components/dialog";
import { setToast } from "@plane/blocks/toast";
import { useTranslation } from "@plane/i18n";
import { useUser } from "@/hooks/store/user";
import { TIME_KEYS, timeService } from "@/projectzero/services/time.service";
import type { TItemBrief, TTimeInput, TTimerEntry } from "@/projectzero/services/time.service";
import { TimeEntryForm } from "./entry-form";
import { refreshTime } from "./refresh";
import { TimerPopover } from "./timer-popover";

const keyOf = (item: TItemBrief) => `${item.project_identifier}-${item.sequence_id}`;

/** A key or a name, in either direction, among our own words. */
const isolate = (text: string) => `\u2068${text}\u2069`;

/**
 * All open timers in one top bar control, and the question about a timer
 * that was stopped after 12 hours. The question comes once each time the app opens, until it is answered.
 */
export const ProjectZeroRunningTimer = observer(function ProjectZeroRunningTimer() {
  const { data: user } = useUser();
  // A running timer can be stopped in another tab or by the upkeep job, so it is asked again now and then; one
  // started in another tab shows when this tab is looked at again.
  const read = useSWR(user ? TIME_KEYS.timer(user.id) : null, () => timeService.timer(), {
    refreshInterval: (data) => (data?.timers.length ? 60_000 : 0),
    revalidateOnFocus: true,
    shouldRetryOnError: false,
  });
  const [later, setLater] = useState<string[]>([]);
  const timers = read.data?.timers ?? [];
  const question = read.data?.asks.find((entry) => entry.item && !later.includes(entry.id));

  return (
    <>
      {timers.length > 0 && <TimerPopover timers={timers} />}
      {question?.item && (
        <TwelveHours
          key={question.id}
          entry={question}
          item={question.item}
          onLater={() => setLater((ids) => [...ids, question.id])}
        />
      )}
    </>
  );
});

type TQuestionProps = { entry: TTimerEntry; item: TItemBrief; onLater: () => void };

function TwelveHours({ entry, item, onLater }: TQuestionProps) {
  const { t } = useTranslation();

  const save = async (input: TTimeInput) => {
    await timeService.change(entry.id, input);
    setToast({ type: "success", title: t("pz-time:question.saved") });
    void refreshTime();
  };

  return (
    <Dialog open onOpenChange={(open) => !open && onLater()}>
      <DialogContent size="sm">
        <DialogMain>
          <DialogHeader>
            <DialogHeading>
              <DialogTitle>{t("pz-time:question.title", { key: isolate(keyOf(item)) })}</DialogTitle>
              <DialogDescription>{t("pz-time:question.text", { name: isolate(item.name) })}</DialogDescription>
            </DialogHeading>
          </DialogHeader>
          <DialogBody>
            <TimeEntryForm
              initial={{ entry_date: entry.entry_date, minutes: entry.minutes, note: entry.note }}
              saveLabel={t("pz-time:question.save")}
              closeLabel={t("pz-time:question.later")}
              onSave={save}
              onClose={onLater}
            />
          </DialogBody>
        </DialogMain>
      </DialogContent>
    </Dialog>
  );
}
