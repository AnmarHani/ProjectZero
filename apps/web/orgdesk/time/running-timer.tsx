// SPDX-License-Identifier: AGPL-3.0-only

import { useState } from "react";
import { observer } from "mobx-react";
import { useParams } from "next/navigation";
import Link from "next/link";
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
import { Icon } from "@makeplane/propel/components/icon";
import { IconButton } from "@makeplane/propel/components/icon-button";
import { Tooltip } from "@makeplane/propel/components/tooltip";
import { StopOutline } from "@makeplane/propel/icons";
import { setToast } from "@plane/blocks/toast";
import { useTranslation } from "@plane/i18n";
import { useUser } from "@/hooks/store/user";
import type { TOdError } from "@/orgdesk/services/od-api.service";
import { TIME_KEYS, timeService } from "@/orgdesk/services/time.service";
import type { TItemBrief, TTimeInput, TTimerEntry } from "@/orgdesk/services/time.service";
import { durationKey, elapsed } from "./duration";
import { TimeEntryForm } from "./entry-form";
import { refreshTime } from "./refresh";
import { useMinuteClock } from "./use-minute-clock";

const keyOf = (item: TItemBrief) => `${item.project_identifier}-${item.sequence_id}`;

/** A key or a name, in either direction, among our own words. */
const isolate = (text: string) => `\u2068${text}\u2069`;

/**
 * The person's running timer in the top bar, shown only while it runs (FR-25.1), and the question about a timer
 * that was stopped after 12 hours. The question comes once each time the app opens, until it is answered.
 */
export const OrgdeskRunningTimer = observer(function OrgdeskRunningTimer() {
  const { data: user } = useUser();
  // A running timer can be stopped in another tab or by the upkeep job, so it is asked again now and then; one
  // started in another tab shows when this tab is looked at again.
  const read = useSWR(user ? TIME_KEYS.timer : null, () => timeService.timer(), {
    refreshInterval: (data) => (data?.running ? 60_000 : 0),
    revalidateOnFocus: true,
    shouldRetryOnError: false,
  });
  const [later, setLater] = useState<string[]>([]);
  const running = read.data?.running ?? null;
  const question = read.data?.asks.find((entry) => entry.item && !later.includes(entry.id));

  return (
    <>
      {running && <TimerPill entry={running} />}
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

function TimerPill({ entry }: { entry: TTimerEntry }) {
  const { t } = useTranslation();
  const { workspaceSlug } = useParams();
  const [stopping, setStopping] = useState(false);
  const now = useMinuteClock(true);
  const time = t(...durationKey(entry.started_at ? elapsed(entry.started_at, now) : 0));
  const { item } = entry;
  const label = item ? t("od-time:bar.on_item", { name: isolate(item.name) }) : t("od-time:bar.on_hidden");

  const stop = async () => {
    setStopping(true);
    try {
      const stopped = await timeService.stop();
      setToast({ type: "success", title: t("od-time:bar.stopped", { time: t(...durationKey(stopped.minutes)) }) });
    } catch (error) {
      setToast({ type: "error", title: (error as TOdError).message || t("od-common:try_again") });
    } finally {
      setStopping(false);
      void refreshTime();
    }
  };

  const face = (
    <>
      <span aria-hidden className="size-2 shrink-0 animate-pulse rounded-full bg-accent-primary" />
      {item && (
        <bdi dir="ltr" className="hidden text-secondary sm:inline">
          {keyOf(item)}
        </bdi>
      )}
      <span className="tabular-nums">{time}</span>
    </>
  );

  return (
    <div
      role="status"
      aria-label={`${label}: ${time}`}
      className="me-1 flex h-7 shrink-0 items-center gap-0.5 rounded-md border border-subtle bg-layer-1 ps-2 pe-0.5 text-body-xs-medium text-primary"
    >
      {item ? (
        <Tooltip label={label} side="bottom">
          <Link
            href={`/${workspaceSlug?.toString()}/browse/${keyOf(item)}/`}
            className="flex items-center gap-1.5 rounded-sm pe-1 hover:text-accent-primary"
          >
            {face}
          </Link>
        </Tooltip>
      ) : (
        <span className="flex items-center gap-1.5 pe-1">{face}</span>
      )}
      <IconButton
        variant="ghost"
        size="xs"
        icon={<Icon icon={StopOutline} size="sm" />}
        aria-label={t("od-time:bar.stop")}
        loading={stopping}
        onClick={() => void stop()}
      />
    </div>
  );
}

type TQuestionProps = { entry: TTimerEntry; item: TItemBrief; onLater: () => void };

function TwelveHours({ entry, item, onLater }: TQuestionProps) {
  const { t } = useTranslation();

  const save = async (input: TTimeInput) => {
    await timeService.change(entry.id, input);
    setToast({ type: "success", title: t("od-time:question.saved") });
    void refreshTime();
  };

  return (
    <Dialog open onOpenChange={(open) => !open && onLater()}>
      <DialogContent size="sm">
        <DialogMain>
          <DialogHeader>
            <DialogHeading>
              <DialogTitle>{t("od-time:question.title", { key: isolate(keyOf(item)) })}</DialogTitle>
              <DialogDescription>{t("od-time:question.text", { name: isolate(item.name) })}</DialogDescription>
            </DialogHeading>
          </DialogHeader>
          <DialogBody>
            <TimeEntryForm
              initial={{ entry_date: entry.entry_date, minutes: entry.minutes, note: entry.note }}
              saveLabel={t("od-time:question.save")}
              closeLabel={t("od-time:question.later")}
              onSave={save}
              onClose={onLater}
            />
          </DialogBody>
        </DialogMain>
      </DialogContent>
    </Dialog>
  );
}
