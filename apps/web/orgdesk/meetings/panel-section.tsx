// SPDX-License-Identifier: AGPL-3.0-only

import { useState } from "react";
import type { ComponentProps, ReactNode } from "react";
import { observer } from "mobx-react";
import useSWR from "swr";
import { Button } from "@makeplane/propel/components/button";
import { Icon } from "@makeplane/propel/components/icon";
import {
  CalendarOutline,
  ClockOutline,
  CloseCircleOutline,
  InfoOutline,
  LinkOutline,
  MembersOutline,
  PhoneOutline,
  PinOutline,
  UserOutline,
  VideoOutline,
  WarningTriangleOutline,
} from "@makeplane/propel/icons";
import { useTranslation } from "@plane/i18n";
import { SidebarPropertyListItem } from "@/components/common/layout/sidebar/property-list-item";
import { IssueDetailSidebarGroup } from "@/components/issues/issue-detail/sidebar-group";
import { useIssueDetail } from "@/hooks/store/use-issue-detail";
import { useUser } from "@/hooks/store/user";
import type { TMeetingPerson } from "@/orgdesk/services/emergency.service";
import { meetingsService } from "@/orgdesk/services/meetings.service";
import type { TMeeting } from "@/orgdesk/services/meetings.service";
import { useOrgdesk } from "@/orgdesk/store/use-orgdesk";
import { OrgdeskMeetingEdit } from "./panel-edit";
import { dayText, momentText } from "./times";
import { isWebAddress } from "./web-address";

type Props = {
  workspaceSlug: string;
  projectId: string;
  issueId: string;
  /** Plane's own lock on the item. The server's `can_edit` decides as well. */
  disabled: boolean;
};

/** Only an address on the web opens, so that a link saved by hand cannot run anything in the page. */

/** Text from Calendly or a person, in either direction, among our own words. */
const isolate = (text: string) => `\u2068${text}\u2069`;

/**
 * The section "Meeting" of the Properties panel, which the item page and the peek view share (FR-33.2). It shows
 * nothing for an item that is not a Meeting, and nothing of the Meeting goes into Plane's own parts of the item.
 */
export const OrgdeskMeetingSection = observer(function OrgdeskMeetingSection(props: Props) {
  const { workspaceSlug, projectId, issueId, disabled } = props;
  const { t } = useTranslation();
  const { data: user } = useUser();
  const { fetchIssue } = useIssueDetail();
  const { meetingRows } = useOrgdesk();
  const [isEditing, setIsEditing] = useState(false);
  const [isTakenOver, setIsTakenOver] = useState(false);
  // One question for the whole session: whether the reader can see any Meeting at all.
  const meta = useSWR(user ? `od-meetings-meta:${user.id}` : null, () => meetingsService.meta(), {
    revalidateOnFocus: false,
    dedupingInterval: 60_000,
  });
  const read = useSWR(
    meta.data?.in_use ? `od-meeting:${issueId}` : null,
    async () => (await meetingsService.read([issueId])).meetings[issueId] ?? null,
    { revalidateOnFocus: true }
  );

  const failed = meta.error || read.error;
  if (!failed && !read.data) return null;

  const saved = async (meeting: TMeeting) => {
    setIsEditing(false);
    // Its row shows the new time too.
    meetingRows.saved(meeting);
    await read.mutate(meeting, { revalidate: false });
    // FR-33.5: the server moved the item's start and due dates with the meeting.
    await fetchIssue(workspaceSlug, projectId, issueId).catch(() => undefined);
  };
  const takenOver = async () => {
    setIsEditing(false);
    setIsTakenOver(true);
    await read.mutate();
  };
  const meeting = read.data;

  return (
    <>
      <div className="w-full border-t border-subtle" />
      <IssueDetailSidebarGroup label={t("od-meetings:panel.title")}>
        {failed ? (
          <div
            role="alert"
            className="flex flex-wrap items-center justify-between gap-2 text-body-xs-regular text-secondary"
          >
            {t("od-meetings:panel.not_loaded")}
            <Button
              variant="secondary"
              size="sm"
              stretch="auto"
              label={t("common.retry")}
              onClick={() => void (meta.error ? meta.mutate() : read.mutate())}
            />
          </div>
        ) : (
          meeting && (
            <>
              {isTakenOver && (
                <Notice icon={InfoOutline} tone="text-warning-primary">
                  {t("od-meetings:edit.error.set_in_calendly")}
                </Notice>
              )}
              {isEditing ? (
                <OrgdeskMeetingEdit
                  meeting={meeting}
                  onSaved={(next) => void saved(next)}
                  onTakenOver={() => void takenOver()}
                  onClose={() => setIsEditing(false)}
                />
              ) : (
                <MeetingRows
                  meeting={meeting}
                  onEdit={
                    !disabled && meeting.can_edit && !meeting.set_in_calendly
                      ? () => {
                          setIsTakenOver(false);
                          setIsEditing(true);
                        }
                      : undefined
                  }
                />
              )}
            </>
          )
        )}
      </IssueDetailSidebarGroup>
    </>
  );
});

type TRowsProps = { meeting: TMeeting; onEdit?: () => void };

const MeetingRows = observer(function MeetingRows({ meeting, onEdit }: TRowsProps) {
  const { t, currentLocale } = useTranslation();
  const { data: user } = useUser();
  const zone = user?.user_timezone || "UTC";
  const when = (time: string) => momentText(time, currentLocale, zone);
  const day = (time: string) => dayText(time, currentLocale, zone);
  const { moved, cancelled } = meeting;

  return (
    <div className="flex flex-col gap-1">
      {cancelled && (
        <Notice icon={CloseCircleOutline} tone="text-danger-primary">
          {t(`od-meetings:panel.cancelled.${cancelled.by || "unknown"}`, { date: day(cancelled.at) })}
          {cancelled.reason && (
            <>
              {" "}
              <bdi dir="auto">{t("od-meetings:panel.cancelled.reason", { reason: cancelled.reason })}</bdi>
            </>
          )}
        </Notice>
      )}
      {moved && (
        <Notice icon={WarningTriangleOutline} tone="text-warning-primary">
          {t("od-meetings:panel.moved", { date: day(moved.at), old: when(moved.from) })}
        </Notice>
      )}
      <SidebarPropertyListItem icon={CalendarOutline} label={t("od-meetings:panel.starts")}>
        <span className="px-2 text-body-xs-regular text-primary">{when(meeting.starts_at)}</span>
      </SidebarPropertyListItem>
      <SidebarPropertyListItem icon={ClockOutline} label={t("od-meetings:panel.ends")}>
        <span className="px-2 text-body-xs-regular text-primary">{when(meeting.ends_at)}</span>
      </SidebarPropertyListItem>
      <p className="text-caption-sm-regular text-tertiary">
        {t("od-meetings:panel.time_zone", { zone: isolate(zone) })}
      </p>
      <Place meeting={meeting} />
      <JoinLink meeting={meeting} />
      {meeting.hosts.length > 0 && (
        <SidebarPropertyListItem icon={UserOutline} label={t("od-meetings:panel.hosts")}>
          <bdi className="min-w-0 px-2 text-body-xs-regular break-words text-primary">
            {meeting.hosts.map(({ name }) => name).join(currentLocale === "ar" ? "، " : ", ")}
          </bdi>
        </SidebarPropertyListItem>
      )}
      <Participants meeting={meeting} />
      {meeting.set_in_calendly && (
        <Notice icon={InfoOutline} tone="text-tertiary">
          {t("od-meetings:panel.follows_calendly")}
        </Notice>
      )}
      {onEdit && (
        <div className="pt-1">
          <Button variant="secondary" size="sm" stretch="auto" label={t("common.edit")} onClick={onEdit} />
        </div>
      )}
    </div>
  );
});

type TNotice = { icon: ComponentProps<typeof Icon>["icon"]; tone: string; children: ReactNode };

function Notice({ icon, tone, children }: TNotice) {
  return (
    <p className={`flex items-start gap-1.5 py-1 text-body-xs-regular ${tone}`}>
      <Icon icon={icon} size="sm" />
      <span className="min-w-0 break-words">{children}</span>
    </p>
  );
}

function Place({ meeting }: { meeting: TMeeting }) {
  const { t } = useTranslation();
  const { place_kind, place } = meeting;
  if (!place && place_kind !== "phone") return null;
  const icon = place_kind === "phone" ? PhoneOutline : place_kind === "online" ? VideoOutline : PinOutline;
  return (
    <SidebarPropertyListItem icon={icon} label={t("od-meetings:panel.place")}>
      <span className="min-w-0 px-2 text-body-xs-regular break-words text-primary">
        {place ? <bdi dir="auto">{place}</bdi> : t("od-meetings:panel.phone")}
      </span>
    </SidebarPropertyListItem>
  );
}

function JoinLink({ meeting }: { meeting: TMeeting }) {
  const { t } = useTranslation();
  const { join_url, join_state } = meeting;
  const usable = !!join_url && isWebAddress(join_url);
  if (!usable && !join_state) return null;
  return (
    <SidebarPropertyListItem icon={LinkOutline} label={t("od-meetings:panel.join_link")}>
      {usable ? (
        <a
          href={join_url}
          target="_blank"
          rel="noopener noreferrer"
          title={join_url}
          className="px-2 text-body-xs-medium text-link-primary hover:text-link-primary-hover"
        >
          {t("od-meetings:panel.join")}
        </a>
      ) : (
        <span className="px-2 text-body-xs-regular text-tertiary">
          {t(join_state === "failed" ? "od-meetings:panel.link_failed" : "od-meetings:panel.link_pending")}
        </span>
      )}
    </SidebarPropertyListItem>
  );
}

function Participants({ meeting }: { meeting: TMeeting }) {
  const { t } = useTranslation();
  const { people, more_people, emptied } = meeting;
  return (
    <SidebarPropertyListItem icon={MembersOutline} label={t("od-meetings:panel.participants")}>
      <div className="flex min-w-0 flex-col gap-2 px-2 py-1.5 text-body-xs-regular text-primary">
        {emptied === "people" ? (
          <span className="text-tertiary">{t("od-meetings:panel.people_removed")}</span>
        ) : people.length === 0 ? (
          <span className="text-tertiary">{t("od-meetings:panel.nobody")}</span>
        ) : (
          <ul className="flex flex-col gap-2">
            {people.map((person) => (
              <Person key={`${person.kind} ${person.email} ${person.name}`} person={person} />
            ))}
          </ul>
        )}
        {more_people > 0 && (
          <span className="text-tertiary">{t("od-meetings:panel.more", { count: more_people })}</span>
        )}
        {emptied === "answers" && <span className="text-tertiary">{t("od-meetings:panel.answers_removed")}</span>}
      </div>
    </SidebarPropertyListItem>
  );
}

function Person({ person }: { person: TMeetingPerson }) {
  const { t } = useTranslation();
  const { name, email, user_id, answers } = person;
  return (
    <li className="flex min-w-0 flex-col gap-0.5">
      <bdi className="break-words" dir="auto">
        {name}
      </bdi>
      {email && (
        <span className="break-all text-tertiary" dir="ltr">
          {email}
        </span>
      )}
      {user_id && <span className="text-tertiary">{t("od-meetings:panel.inside")}</span>}
      {answers.length > 0 && (
        <details>
          <summary className="cursor-pointer text-body-xs-medium text-secondary">
            {t("od-meetings:panel.answers")}
          </summary>
          <dl className="mt-1 flex flex-col gap-1 ps-3">
            {answers.map(({ question, answer }) => (
              <div key={`${question}\n${answer}`}>
                <dt className="text-tertiary" dir="auto">
                  {question}
                </dt>
                <dd className="break-words whitespace-pre-wrap" dir="auto">
                  {answer}
                </dd>
              </div>
            ))}
          </dl>
        </details>
      )}
    </li>
  );
}
