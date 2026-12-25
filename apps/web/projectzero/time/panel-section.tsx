// SPDX-License-Identifier: AGPL-3.0-only

import { useState } from "react";
import type { ComponentProps, ReactNode } from "react";
import { observer } from "mobx-react";
import useSWR from "swr";
import { Button } from "@makeplane/propel/components/button";
import { Icon } from "@makeplane/propel/components/icon";
import { IconButton } from "@makeplane/propel/components/icon-button";
import {
  ClockOutline,
  DeleteOutline,
  DollarOutline,
  EditOutline,
  InfoOutline,
  LockOutline,
  PlayOutline,
  PlusCircleOutline,
  WarningTriangleOutline,
} from "@makeplane/propel/icons";
import { ConfirmDialog } from "@plane/blocks/dialog";
import { setToast } from "@plane/blocks/toast";
import { useTranslation } from "@plane/i18n";
import { SidebarPropertyListItem } from "@/components/common/layout/sidebar/property-list-item";
import { IssueDetailSidebarGroup } from "@/components/issues/issue-detail/sidebar-group";
import { useMember } from "@/hooks/store/use-member";
import { useUser } from "@/hooks/store/user";
import { OfEstimate } from "@/projectzero/effort/columns";
import { displayValue } from "@/projectzero/fields/format";
import { dayText } from "@/projectzero/meetings/times";
import type { TPzError } from "@/projectzero/services/pz-api.service";
import { TIME_KEYS, timeService } from "@/projectzero/services/time.service";
import type { TItemTime, TTimeEntry, TTimeInput } from "@/projectzero/services/time.service";
import { activeMinutes, durationKey, isOpenTimer, timerClock, todayIn } from "./duration";
import { TimeEntryForm } from "./entry-form";
import { refreshTime } from "./refresh";
import { TimerControls } from "./timer-controls";
import { useMinuteClock } from "./use-minute-clock";

type Props = {
  issueId: string;
  /** An archived item keeps its time, and nobody logs more on it. */
  archived: boolean;
};

/** How many entries show before "Show all". */
const FIRST_SHOWN = 5;

/** A day as the server sends it, `2026-12-18`, said in the reader's language. */
const dayOf = (day: string, locale: string) => dayText(`${day}T00:00:00Z`, locale, "UTC");

const failed = (error: unknown, fallback: string) =>
  setToast({ type: "error", title: (error as TPzError).message || fallback });

/**
 * The section "Time" of the Properties panel: the item's total, a timer, time added by hand
 * and every entry. It shows nothing where the project's switch is off and nobody logged time on the item.
 */
export const ProjectZeroTimeSection = observer(function ProjectZeroTimeSection({ issueId, archived }: Props) {
  const { t } = useTranslation();
  const { data: viewer } = useUser();
  const read = useSWR(viewer ? TIME_KEYS.item(viewer.id, issueId) : null, () => timeService.item(issueId), {
    revalidateOnFocus: true,
  });
  const code = (read.error as TPzError | undefined)?.code;

  if (code === "not_found") return null;
  if (!read.error && (!read.data || (!read.data.on && read.data.count === 0))) return null;

  return (
    <>
      <div className="w-full border-t border-subtle" />
      <IssueDetailSidebarGroup label={t("pz-time:panel.title")}>
        {read.error || !read.data ? (
          <div
            role="alert"
            className="flex flex-wrap items-center justify-between gap-2 text-body-xs-regular text-secondary"
          >
            {t("pz-time:panel.not_loaded")}
            <Button
              variant="secondary"
              size="sm"
              stretch="auto"
              label={t("common.retry")}
              onClick={() => void read.mutate()}
            />
          </div>
        ) : (
          <TimeRows issueId={issueId} time={read.data} archived={archived} />
        )}
      </IssueDetailSidebarGroup>
    </>
  );
});

type TRowsProps = { issueId: string; time: TItemTime; archived: boolean };

const TimeRows = observer(function TimeRows({ issueId, time, archived }: TRowsProps) {
  const { t, currentLocale } = useTranslation();
  const { data: user } = useUser();
  const [adding, setAdding] = useState(false);
  const [changing, setChanging] = useState<TTimeEntry | null>(null);
  const [removing, setRemoving] = useState<TTimeEntry | null>(null);
  const [busy, setBusy] = useState<"start" | "remove" | null>(null);
  const [showAll, setShowAll] = useState(false);

  const mine = (entry: TTimeEntry) => entry.user_id === user?.id;
  const open = time.entries.find((entry) => isOpenTimer(entry) && mine(entry));
  const now = useMinuteClock(
    time.entries.some((entry) => entry.running),
    open?.running ? 1000 : 15_000
  );
  const asked = time.entries.filter((entry) => entry.asks_time && mine(entry));
  const canLog = time.on && time.can_log && !archived;
  // A running timer holds 0 minutes on the server until it stops, so the total counts its time so far.
  const counting = time.entries.reduce((sum, entry) => sum + (isOpenTimer(entry) ? activeMinutes(entry, now) : 0), 0);
  const [totalKey, totalValues] = durationKey(time.total_minutes + counting);
  const shown = showAll ? time.entries : time.entries.slice(0, FIRST_SHOWN);

  const start = async () => {
    setBusy("start");
    try {
      await timeService.start(issueId);
    } catch (error) {
      failed(error, t("pz-common:try_again"));
    } finally {
      await refreshTime();
      setBusy(null);
    }
  };

  const add = async (input: TTimeInput) => {
    await timeService.add(issueId, input);
    setAdding(false);
    setToast({ type: "success", title: t("pz-time:panel.added") });
    void refreshTime();
  };

  const change = async (input: TTimeInput) => {
    if (!changing) return;
    await timeService.change(changing.id, input);
    setChanging(null);
    void refreshTime();
  };

  const remove = async () => {
    if (!removing) return;
    setBusy("remove");
    try {
      await timeService.remove(removing.id);
      setRemoving(null);
    } catch (error) {
      failed(error, t("pz-common:try_again"));
    } finally {
      setBusy(null);
      void refreshTime();
    }
  };

  const today = todayIn(user?.user_timezone || "UTC");

  return (
    <div className="flex flex-col gap-1">
      {!time.on && (
        <Notice icon={InfoOutline} tone="text-tertiary">
          {t("pz-time:panel.off")}
        </Notice>
      )}
      {asked.length > 0 && (
        <Notice icon={WarningTriangleOutline} tone="text-warning-primary">
          {t("pz-time:panel.asks_time", { count: asked.length })}
        </Notice>
      )}
      <SidebarPropertyListItem icon={ClockOutline} label={t("pz-time:panel.total")}>
        <span className="px-2 text-body-xs-regular text-primary">
          {t(totalKey, totalValues)}
          <OfEstimate issueId={issueId} minutes={time.total_minutes + counting} />
          {time.count > 0 && (
            <span className="text-tertiary"> · {t("pz-time:panel.entries", { count: time.count })}</span>
          )}
        </span>
      </SidebarPropertyListItem>
      {time.cost && (
        <SidebarPropertyListItem icon={DollarOutline} label={t("pz-time:panel.cost")}>
          <bdi className="px-2 text-body-xs-regular text-primary tabular-nums">
            {displayValue(
              { type: "money", options: [], config: { currency: time.cost.currency } },
              time.cost.amount,
              currentLocale,
              "UTC"
            )}
          </bdi>
        </SidebarPropertyListItem>
      )}
      {time.locked_until && (
        <Notice icon={LockOutline} tone="text-tertiary">
          {t("pz-time:panel.locked", { date: dayOf(time.locked_until, currentLocale) })}
        </Notice>
      )}

      {open && (
        <div className="flex flex-wrap items-center justify-between gap-2 py-1">
          <span className="flex items-baseline gap-1.5 text-body-xs-medium text-primary">
            {t(open.running ? "pz-time:panel.running_mark" : "pz-time:panel.paused_mark")}
            <bdi dir="ltr" className="tabular-nums">
              {timerClock(open, now)}
            </bdi>
          </span>
          <TimerControls
            key={open.id}
            entry={open}
            canPause={canLog && open.can_change}
            canStop={!time.locked_until || open.entry_date > time.locked_until}
          />
        </div>
      )}

      {canLog && !adding && !changing && (
        <div className="flex flex-wrap gap-2 py-1">
          {!open && (
            <Button
              variant="secondary"
              size="sm"
              stretch="auto"
              icon={<Icon icon={PlayOutline} size="sm" />}
              label={t("pz-time:panel.start")}
              loading={busy === "start"}
              onClick={() => void start()}
            />
          )}
          <Button
            variant="secondary"
            size="sm"
            stretch="auto"
            icon={<Icon icon={PlusCircleOutline} size="sm" />}
            label={t("pz-time:panel.add")}
            onClick={() => setAdding(true)}
          />
        </div>
      )}

      {adding && (
        <TimeEntryForm
          initial={{ entry_date: today, minutes: 0, note: "" }}
          saveLabel={t("pz-time:panel.add")}
          onSave={add}
          onClose={() => setAdding(false)}
        />
      )}
      {changing && (
        <TimeEntryForm
          initial={{ entry_date: changing.entry_date, minutes: changing.minutes, note: changing.note }}
          saveLabel={t("save")}
          onSave={change}
          onClose={() => setChanging(null)}
        />
      )}

      {time.entries.length > 0 && (
        <ul aria-label={t("pz-time:panel.list")} className="flex flex-col divide-y divide-subtle">
          {shown.map((entry) => (
            <EntryRow
              key={entry.id}
              entry={entry}
              now={now}
              onChange={entry.can_change && !isOpenTimer(entry) && !archived ? () => setChanging(entry) : undefined}
              onRemove={entry.can_change && !isOpenTimer(entry) && !archived ? () => setRemoving(entry) : undefined}
            />
          ))}
        </ul>
      )}
      {time.entries.length > FIRST_SHOWN && (
        <div>
          <Button
            variant="ghost"
            size="sm"
            stretch="auto"
            label={
              showAll ? t("pz-time:panel.show_fewer") : t("pz-time:panel.show_all", { count: time.entries.length })
            }
            onClick={() => setShowAll(!showAll)}
          />
        </div>
      )}
      {time.count > time.entries.length && showAll && (
        <p className="text-caption-sm-regular text-tertiary">
          {t("pz-time:panel.newest_only", { count: time.entries.length })}
        </p>
      )}

      <ConfirmDialog
        isOpen={!!removing}
        isSubmitting={busy === "remove"}
        variant="danger"
        title={t("pz-time:remove.title")}
        content={
          removing
            ? t("pz-time:remove.text", {
                time: t(...durationKey(removing.minutes)),
                date: dayOf(removing.entry_date, currentLocale),
              })
            : ""
        }
        primaryButtonText={{ default: t("pz-time:remove.action"), loading: t("pz-time:remove.action") }}
        handleClose={() => setRemoving(null)}
        handleSubmit={remove}
      />
    </div>
  );
});

type TEntryProps = { entry: TTimeEntry; now: number; onChange?: () => void; onRemove?: () => void };

const EntryRow = observer(function EntryRow({ entry, now, onChange, onRemove }: TEntryProps) {
  const { t, currentLocale } = useTranslation();
  const { getUserDetails } = useMember();
  const person = getUserDetails(entry.user_id);
  const minutes = isOpenTimer(entry) ? activeMinutes(entry, now) : entry.minutes;
  return (
    <li className="flex min-w-0 items-start gap-2 py-1.5 text-body-xs-regular">
      <div className="flex min-w-0 grow flex-col gap-0.5">
        <div className="flex flex-wrap items-baseline gap-x-2">
          <bdi className="text-body-xs-medium text-primary">{person?.display_name ?? t("pz-time:panel.someone")}</bdi>
          <span className="text-primary">{t(...durationKey(minutes))}</span>
          {isOpenTimer(entry) && (
            <span className="text-accent-primary">
              {t(entry.running ? "pz-time:panel.running_mark" : "pz-time:panel.paused_mark")}
            </span>
          )}
          {entry.asks_time && <span className="text-warning-primary">{t("pz-time:panel.asks_mark")}</span>}
        </div>
        <span className="text-tertiary">{dayOf(entry.entry_date, currentLocale)}</span>
        {entry.note && (
          <bdi dir="auto" className="break-words whitespace-pre-wrap text-secondary">
            {entry.note}
          </bdi>
        )}
      </div>
      {(onChange || onRemove) && (
        <div className="flex shrink-0 gap-1">
          {onChange && (
            <IconButton
              variant="ghost"
              size="sm"
              icon={<Icon icon={EditOutline} size="sm" />}
              aria-label={t("pz-time:panel.change")}
              onClick={onChange}
            />
          )}
          {onRemove && (
            <IconButton
              variant="ghost"
              size="sm"
              icon={<Icon icon={DeleteOutline} size="sm" />}
              aria-label={t("pz-time:panel.remove")}
              onClick={onRemove}
            />
          )}
        </div>
      )}
    </li>
  );
});

type TNotice = { icon: ComponentProps<typeof Icon>["icon"]; tone: string; children: ReactNode };

function Notice({ icon, tone, children }: TNotice) {
  return (
    <p className="flex items-start gap-1.5 py-1 text-body-xs-regular">
      <span className={tone}>
        <Icon icon={icon} size="sm" />
      </span>
      <span className={`min-w-0 break-words ${tone}`}>{children}</span>
    </p>
  );
}
