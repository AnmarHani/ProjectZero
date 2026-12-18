// SPDX-License-Identifier: AGPL-3.0-only

import { useEffect } from "react";
import type { MouseEvent } from "react";
import { observer } from "mobx-react";
import { CalendarOutline } from "@makeplane/propel/icons";
import { Tooltip } from "@makeplane/propel/components/tooltip";
import { Row } from "@plane/blocks/layout";
import { useTranslation } from "@plane/i18n";
import type { IIssueDisplayProperties } from "@plane/types";
import { usePlatformOS } from "@/hooks/use-platform-os";
import { useOrgdesk } from "@/orgdesk/store/use-orgdesk";
import { withMeetingColumn } from "./columns";
import { useRowMeeting, useZone } from "./row-chips";
import { clockText, rangeText } from "./times";
import { isWebAddress } from "./web-address";

export { isMeetingColumn, MEETING_COLUMN, withMeetingColumn } from "./columns";

type TColumn = keyof IIssueDisplayProperties;

/** The table's columns with "Meeting" among them, for a view that is drawn by an observer. */
export const useMeetingColumn = (
  columns: TColumn[],
  displayProperties: IIssueDisplayProperties | undefined
): TColumn[] => {
  const { meetingRows } = useOrgdesk();
  useEffect(() => meetingRows.askWhetherInUse(), [meetingRows]);
  return withMeetingColumn(columns, displayProperties, meetingRows.hasMeetings);
};

/** The head of the column. It cannot sort: a time is not one of Plane's orders. */
export function OrgdeskMeetingHeader() {
  const { t } = useTranslation();
  return (
    <th
      tabIndex={0}
      className="h-11 min-w-36 border-e-[0.5px] border-b-[0.5px] border-subtle bg-layer-1 py-1 text-body-xs-medium nth-last-2:border-e-0"
    >
      <Row className="flex w-full items-center gap-1.5 py-2 text-body-xs-regular text-secondary">
        <CalendarOutline className="size-4 shrink-0 text-placeholder" />
        <span className="truncate">{t("od-meetings:panel.title")}</span>
      </Row>
    </th>
  );
}

/** The row opens the item: a press on "Join" stays on the link. */
const stay = (event: MouseEvent) => event.stopPropagation();

/** "10:00 to 10:30" and "Join" in a row of the table. Empty for an item that is not a Meeting. Only to be read. */
export const OrgdeskMeetingCell = observer(function OrgdeskMeetingCell({ issueId }: { issueId: string }) {
  const { t, currentLocale } = useTranslation();
  const { isMobile } = usePlatformOS();
  const zone = useZone();
  const meeting = useRowMeeting(issueId);
  const link = meeting?.join_url && isWebAddress(meeting.join_url) ? meeting.join_url : undefined;
  return (
    <td
      tabIndex={0}
      className="h-11 min-w-36 border-e-[0.5px] border-subtle text-body-xs-regular after:absolute after:-bottom-px after:w-full after:border-b-[0.5px] after:border-subtle nth-last-2:border-e-0"
    >
      <Row className="flex h-11 w-full items-center gap-2 border-b-[0.5px] border-subtle group-[.selected-issue-row]:bg-accent-primary/5 hover:bg-layer-transparent-hover group-[.selected-issue-row]:hover:bg-accent-primary/10">
        {meeting && (
          <>
            <Tooltip label={rangeText(meeting.starts_at, meeting.ends_at, currentLocale, zone)} disabled={isMobile}>
              <span className="truncate tabular-nums">
                {t("od-meetings:rows.time", {
                  start: clockText(meeting.starts_at, currentLocale, zone),
                  end: clockText(meeting.ends_at, currentLocale, zone),
                })}
              </span>
            </Tooltip>
            {link && (
              <a
                href={link}
                target="_blank"
                rel="noopener noreferrer"
                title={link}
                onClick={stay}
                className="shrink-0 text-link-primary hover:text-link-primary-hover"
              >
                {t("od-meetings:panel.join")}
              </a>
            )}
          </>
        )}
      </Row>
    </td>
  );
});
