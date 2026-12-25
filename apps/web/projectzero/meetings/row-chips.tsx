// SPDX-License-Identifier: AGPL-3.0-only

import { useEffect } from "react";
import type { MouseEvent } from "react";
import { observer } from "mobx-react";
import { ClockOutline, LinkOutline } from "@makeplane/propel/icons";
import { Icon } from "@makeplane/propel/components/icon";
import { Tooltip } from "@makeplane/propel/components/tooltip";
import { Pill } from "@makeplane/propel/elements/pill";
import type { WorkItemPropertyEntry } from "@plane/blocks/work-item-properties";
import { useTranslation } from "@plane/i18n";
import { useUser } from "@/hooks/store/user";
import { usePlatformOS } from "@/hooks/use-platform-os";
import { wallClock } from "@/projectzero/fields/time";
import { useProjectZero } from "@/projectzero/store/use-projectzero";
import type { TMeeting } from "@/projectzero/services/meetings.service";
import { clockRangeText, clockText, rangeText, shortDayText } from "./times";
import { isJoinLink } from "./web-address";

/** Kept on a narrow row before Plane's own chips, the time first. */
const TIME_PRIORITY = -2;
const JOIN_PRIORITY = -1;

/** The row opens the item: a press on a chip that does something of its own stays on the chip. */
const stay = (event: MouseEvent) => event.stopPropagation();

/** The reader's time zone, as in the section. */
export const useZone = () => {
  const { data: user } = useUser();
  return user?.user_timezone || "UTC";
};

/** The Meeting of an item that is drawn, once the rows of the screen were read together. */
export const useRowMeeting = (issueId: string): TMeeting | undefined => {
  const { meetingRows } = useProjectZero();
  useEffect(() => meetingRows.want(issueId), [meetingRows, issueId]);
  return meetingRows.meetingOf(issueId);
};

/** A date is written next to its time when it falls outside the date on the work item, and once for both times. */
export function MeetingRowTime({
  meeting,
  zone,
  dueDate,
}: {
  meeting: TMeeting;
  zone: string;
  dueDate: string | null | undefined;
}) {
  const { t, currentLocale } = useTranslation();
  const { isMobile } = usePlatformOS();
  const dayOf = (time: string) => wallClock(new Date(time), zone)[0];
  const startDay = dayOf(meeting.starts_at);
  const endDay = dayOf(meeting.ends_at);
  const knownDay = dueDate ?? endDay;
  const timeOf = (time: string) => {
    const clock = clockText(time, currentLocale, zone);
    return dayOf(time) === knownDay ? clock : `${shortDayText(time, currentLocale, zone)} ${clock}`;
  };
  const times = clockRangeText(meeting.starts_at, meeting.ends_at, currentLocale, zone);
  const range = rangeText(meeting.starts_at, meeting.ends_at, currentLocale, zone);
  const cancelled = meeting.cancelled ? t("pz-meetings:rows.cancelled") : undefined;
  return (
    <Tooltip label={cancelled ?? range} disabled={isMobile}>
      <span className={meeting.cancelled ? "tabular-nums line-through" : "tabular-nums"}>
        {cancelled && <span className="sr-only">{cancelled} </span>}
        <bdi>
          {startDay !== endDay
            ? t("pz-meetings:rows.time", { start: timeOf(meeting.starts_at), end: timeOf(meeting.ends_at) })
            : startDay === knownDay
              ? times
              : `${shortDayText(meeting.starts_at, currentLocale, zone)} ${times}`}
        </bdi>
      </span>
    </Tooltip>
  );
}

function TimeChip({ meeting, zone, dueDate }: { meeting: TMeeting; zone: string; dueDate?: string | null }) {
  const { t } = useTranslation();
  return (
    <Pill
      size="sm"
      variant="outline"
      render={(pillProps) => {
        const { type: _buttonType, ...spanProps } = pillProps as typeof pillProps & { type?: string };
        return <span {...spanProps} className={`${spanProps.className ?? ""} cursor-[inherit]`} />;
      }}
    >
      <Icon icon={ClockOutline} />
      <span className="sr-only">{t("pz-meetings:panel.title")}</span>
      <MeetingRowTime meeting={meeting} zone={zone} dueDate={dueDate} />
    </Pill>
  );
}

/** "Join", which opens the link in a new tab. */
function JoinChip({ url }: { url: string }) {
  const { t } = useTranslation();
  return (
    <Pill
      size="sm"
      variant="outline"
      render={(pillProps) => {
        const { type: _buttonType, ...anchorProps } = pillProps as typeof pillProps & { type?: string };
        return <a {...anchorProps} href={url} target="_blank" rel="noopener noreferrer" title={url} onClick={stay} />;
      }}
    >
      <Icon icon={LinkOutline} />
      {t("pz-meetings:panel.join")}
    </Pill>
  );
}

/** The time and "Join" chips of a Meeting, for the row of a list or the card of a board. None for another item. */
export const useMeetingChipEntries = (issueId: string, dueDate?: string | null): WorkItemPropertyEntry[] => {
  const { t, currentLocale } = useTranslation();
  const zone = useZone();
  const meeting = useRowMeeting(issueId);
  if (!meeting) return [];

  const { starts_at, ends_at, join_url } = meeting;
  const range = rangeText(starts_at, ends_at, currentLocale, zone);
  const entries: WorkItemPropertyEntry[] = [
    {
      key: "pz_meeting_time",
      hidePriority: TIME_PRIORITY,
      measureKey: `${currentLocale}:${zone}:${starts_at}:${ends_at}:${dueDate}`,
      chip: <TimeChip meeting={meeting} zone={zone} dueDate={dueDate} />,
      menuRow: {
        icon: <Icon icon={ClockOutline} />,
        label: t(meeting.cancelled ? "pz-meetings:rows.cancelled" : "pz-meetings:panel.title"),
        preview: range,
        disabled: true,
      },
    },
  ];
  if (isJoinLink(join_url))
    entries.push({
      key: "pz_meeting_join",
      hidePriority: JOIN_PRIORITY,
      measureKey: currentLocale,
      chip: <JoinChip url={join_url} />,
      menuRow: {
        icon: <Icon icon={LinkOutline} />,
        label: t("pz-meetings:panel.join"),
        onSelect: () => window.open(join_url, "_blank", "noopener,noreferrer"),
      },
    });
  return entries;
};

/** The start time before the title of a calendar block. Nothing for another item. */
export const ProjectZeroCalendarTime = observer(function ProjectZeroCalendarTime({ issueId }: { issueId: string }) {
  const { currentLocale } = useTranslation();
  const zone = useZone();
  const meeting = useRowMeeting(issueId);
  if (!meeting) return null;
  return (
    <span className="shrink-0 text-caption-md-medium text-secondary tabular-nums">
      {clockText(meeting.starts_at, currentLocale, zone)}
    </span>
  );
});
