// SPDX-License-Identifier: AGPL-3.0-only

import { useEffect } from "react";
import type { MouseEvent } from "react";
import { observer } from "mobx-react";
import { CalendarOutline, LinkOutline } from "@makeplane/propel/icons";
import { Icon } from "@makeplane/propel/components/icon";
import { Tooltip } from "@makeplane/propel/components/tooltip";
import { Pill } from "@makeplane/propel/elements/pill";
import type { WorkItemPropertyEntry } from "@plane/blocks/work-item-properties";
import { useTranslation } from "@plane/i18n";
import { useUser } from "@/hooks/store/user";
import { usePlatformOS } from "@/hooks/use-platform-os";
import { useOrgdesk } from "@/orgdesk/store/use-orgdesk";
import type { TMeeting } from "@/orgdesk/services/meetings.service";
import { clockText, rangeText } from "./times";
import { isWebAddress } from "./web-address";

/** Kept on a narrow row before Plane's own chips, the time first (design-ui 8.24, Phone). */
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
  const { meetingRows } = useOrgdesk();
  useEffect(() => meetingRows.want(issueId), [meetingRows, issueId]);
  return meetingRows.meetingOf(issueId);
};

/** "10:00 to 10:30", and the whole of both moments in its tooltip. Only to be read, like Plane's chips that cannot be pressed. */
function TimeChip({ meeting, zone }: { meeting: TMeeting; zone: string }) {
  const { t, currentLocale } = useTranslation();
  const { isMobile } = usePlatformOS();
  const text = t("od-meetings:rows.time", {
    start: clockText(meeting.starts_at, currentLocale, zone),
    end: clockText(meeting.ends_at, currentLocale, zone),
  });
  return (
    <Tooltip label={rangeText(meeting.starts_at, meeting.ends_at, currentLocale, zone)} disabled={isMobile}>
      <Pill
        size="sm"
        variant="outline"
        render={(pillProps) => {
          const { type: _buttonType, ...spanProps } = pillProps as typeof pillProps & { type?: string };
          return <span {...spanProps} className={`${spanProps.className ?? ""} cursor-[inherit]`} />;
        }}
      >
        <Icon icon={CalendarOutline} />
        <span className="sr-only">{t("od-meetings:panel.title")}</span>
        <span className="tabular-nums">{text}</span>
      </Pill>
    </Tooltip>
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
      {t("od-meetings:panel.join")}
    </Pill>
  );
}

/** The time and "Join" chips of a Meeting, for the row of a list or the card of a board. None for another item. */
export const useMeetingChipEntries = (issueId: string): WorkItemPropertyEntry[] => {
  const { t, currentLocale } = useTranslation();
  const zone = useZone();
  const meeting = useRowMeeting(issueId);
  if (!meeting) return [];

  const { starts_at, ends_at, join_url } = meeting;
  const range = rangeText(starts_at, ends_at, currentLocale, zone);
  const entries: WorkItemPropertyEntry[] = [
    {
      key: "od_meeting_time",
      hidePriority: TIME_PRIORITY,
      measureKey: `${currentLocale}:${zone}:${starts_at}:${ends_at}`,
      chip: <TimeChip meeting={meeting} zone={zone} />,
      menuRow: {
        icon: <Icon icon={CalendarOutline} />,
        label: t("od-meetings:panel.title"),
        preview: range,
        disabled: true,
      },
    },
  ];
  if (join_url && isWebAddress(join_url))
    entries.push({
      key: "od_meeting_join",
      hidePriority: JOIN_PRIORITY,
      measureKey: currentLocale,
      chip: <JoinChip url={join_url} />,
      menuRow: {
        icon: <Icon icon={LinkOutline} />,
        label: t("od-meetings:panel.join"),
        onSelect: () => window.open(join_url, "_blank", "noopener,noreferrer"),
      },
    });
  return entries;
};

/** The start time before the title of a calendar block. Nothing for another item. */
export const OrgdeskMeetingStart = observer(function OrgdeskMeetingStart({ issueId }: { issueId: string }) {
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
