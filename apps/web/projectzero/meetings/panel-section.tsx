// SPDX-License-Identifier: AGPL-3.0-only

import { useEffect, useState } from "react";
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
import { useMember } from "@/hooks/store/use-member";
import { useIssueDetail } from "@/hooks/store/use-issue-detail";
import { useUser } from "@/hooks/store/user";
import { meetingsService } from "@/projectzero/services/meetings.service";
import type { TMeeting } from "@/projectzero/services/meetings.service";
import { useProjectZero } from "@/projectzero/store/use-projectzero";
import { MeetingNotes } from "./notes";
import { MeetingParticipant } from "./participant";
import { canEditMeeting, detailKey, meetingEnd, panelKey, readMeeting } from "./panel";
import { ProjectZeroMeetingEdit } from "./panel-edit";
import { dayText, momentText } from "./times";
import { isJoinLink } from "./web-address";

type Props = {
  workspaceSlug: string;
  projectId: string;
  issueId: string;
  /** Plane's own lock on the item. The server's `can_edit` decides as well. */
  disabled: boolean;
};

/** Text from Calendly or a person, in either direction, among our own words. */
const isolate = (text: string) => `\u2068${text}\u2069`;

/**
 * The section "Meeting" of the Properties panel, which the item page and the peek view share. It shows
 * nothing for an item that is not a Meeting, and nothing of the Meeting goes into Plane's own parts of the item.
 */
export const ProjectZeroMeetingSection = observer(function ProjectZeroMeetingSection(props: Props) {
  const { data: user } = useUser();
  if (!user?.id) return null;
  const scope = panelKey(user.id, props);
  return <MeetingPanel key={scope} {...props} userId={user.id} scope={scope} />;
});

const MeetingPanel = observer(function MeetingPanel(props: Props & { userId: string; scope: string }) {
  const { workspaceSlug, projectId, issueId, disabled, userId, scope } = props;
  const { t } = useTranslation();
  const { fetchIssue } = useIssueDetail();
  const { meetingRows } = useProjectZero();
  const [mode, setMode] = useState<"read" | "edit" | "taken-over">("read");
  const meta = useSWR(`pz-meetings-meta:${userId}`, () => meetingsService.meta(), {
    revalidateOnFocus: false,
    dedupingInterval: 60_000,
  });
  const key = detailKey(scope, meta.data?.in_use, meetingRows.hasMeetings);
  const read = useSWR(key, () => readMeeting(issueId, meetingsService.read), {
    keepPreviousData: false,
    revalidateOnFocus: true,
    onSuccess: (meeting) => {
      if (!meeting) meetingRows.forget(issueId);
    },
  });

  const failed = key ? read.error : meta.error;
  const meeting = key ? read.data : null;
  const editable = !failed && canEditMeeting(meeting, disabled);
  useEffect(() => {
    if (!editable) setMode("read");
  }, [editable]);
  if (!failed && !meeting) return null;

  const saved = async (updated: TMeeting) => {
    setMode("read");
    // Its row shows the new time too.
    meetingRows.saved(updated);
    await read.mutate(updated, { revalidate: false });
    // The server moved the item's start and due dates with the meeting.
    await fetchIssue(workspaceSlug, projectId, issueId).catch(() => undefined);
  };
  const takenOver = async () => {
    setMode("taken-over");
    await read.mutate();
    setMode("read");
  };
  const accessChanged = async (missing: boolean) => {
    setMode("read");
    if (missing) meetingRows.forget(issueId);
    await read.mutate(null, { revalidate: !missing });
  };

  return (
    <>
      <div className="w-full border-t border-subtle" />
      <IssueDetailSidebarGroup label={t("pz-meetings:panel.title")}>
        {failed ? (
          <div
            role="alert"
            className="flex flex-wrap items-center justify-between gap-2 text-body-xs-regular text-secondary"
          >
            {t("pz-meetings:panel.not_loaded")}
            <Button
              variant="secondary"
              size="sm"
              stretch="auto"
              label={t("common.retry")}
              onClick={() => void (key ? read.mutate() : meta.mutate())}
            />
          </div>
        ) : (
          meeting && (
            <>
              {mode === "taken-over" && (
                <Notice icon={InfoOutline} tone="text-warning-primary">
                  {t("pz-meetings:edit.error.set_in_calendly")}
                </Notice>
              )}
              {mode === "edit" && editable ? (
                <ProjectZeroMeetingEdit
                  meeting={meeting}
                  onSaved={(next) => void saved(next)}
                  onTakenOver={() => void takenOver()}
                  onAccessChanged={(missing) => void accessChanged(missing)}
                  onClose={() => setMode("read")}
                />
              ) : (
                <MeetingRows
                  meeting={meeting}
                  onEdit={editable && mode === "read" ? () => setMode("edit") : undefined}
                />
              )}
              {mode === "read" && <MeetingNotes itemId={issueId} workspaceSlug={workspaceSlug} />}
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
          {t(`pz-meetings:panel.cancelled.${cancelled.by || "unknown"}`, { date: day(cancelled.at) })}
          {cancelled.reason && (
            <>
              {" "}
              <bdi dir="auto">{t("pz-meetings:panel.cancelled.reason", { reason: cancelled.reason })}</bdi>
            </>
          )}
        </Notice>
      )}
      {moved && (
        <Notice icon={WarningTriangleOutline} tone="text-warning-primary">
          {t("pz-meetings:panel.moved", { date: day(moved.at), old: when(moved.from) })}
        </Notice>
      )}
      <SidebarPropertyListItem icon={CalendarOutline} label={t("pz-meetings:panel.starts")}>
        <span className="px-2 text-body-xs-regular text-primary">{when(meeting.starts_at)}</span>
      </SidebarPropertyListItem>
      <SidebarPropertyListItem icon={ClockOutline} label={t("pz-meetings:panel.ends")}>
        <span className="px-2 text-body-xs-regular text-primary">{meetingEnd(meeting, currentLocale, zone)}</span>
      </SidebarPropertyListItem>
      <p className="text-caption-sm-regular text-tertiary">
        {t("pz-meetings:panel.time_zone", { zone: isolate(zone) })}
      </p>
      <Place meeting={meeting} />
      <JoinLink meeting={meeting} />
      {meeting.hosts.length > 0 && (
        <SidebarPropertyListItem icon={UserOutline} label={t("pz-meetings:panel.hosts")}>
          <bdi className="min-w-0 px-2 text-body-xs-regular break-words text-primary">
            {meeting.hosts.map(({ name }) => name).join(currentLocale === "ar" ? "، " : ", ")}
          </bdi>
        </SidebarPropertyListItem>
      )}
      <Participants meeting={meeting} />
      {meeting.set_in_calendly && (
        <Notice icon={InfoOutline} tone="text-tertiary">
          {t("pz-meetings:panel.follows_calendly")}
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
    <SidebarPropertyListItem icon={icon} label={t("pz-meetings:panel.place")}>
      <span className="min-w-0 px-2 text-body-xs-regular break-words text-primary">
        {place ? <bdi dir="auto">{place}</bdi> : t("pz-meetings:panel.phone")}
      </span>
    </SidebarPropertyListItem>
  );
}

function JoinLink({ meeting }: { meeting: TMeeting }) {
  const { t } = useTranslation();
  const { join_url, join_state } = meeting;
  if (!join_url && !join_state) return null;
  return (
    <SidebarPropertyListItem icon={LinkOutline} label={t("pz-meetings:panel.join_link")}>
      {isJoinLink(join_url) ? (
        <a
          href={join_url}
          target="_blank"
          rel="noopener noreferrer"
          title={join_url}
          className="px-2 text-body-xs-medium text-link-primary hover:text-link-primary-hover"
        >
          {t("pz-meetings:panel.join")}
        </a>
      ) : join_url ? (
        <bdi className="min-w-0 px-2 text-body-xs-regular break-all text-primary">{join_url}</bdi>
      ) : (
        <span className="px-2 text-body-xs-regular text-tertiary">
          {t(join_state === "failed" ? "pz-meetings:panel.link_failed" : "pz-meetings:panel.link_pending")}
        </span>
      )}
    </SidebarPropertyListItem>
  );
}

const Participants = observer(function Participants({ meeting }: { meeting: TMeeting }) {
  const { getUserDetails } = useMember();
  const { t } = useTranslation();
  const { people, more_people, emptied } = meeting;
  return (
    <SidebarPropertyListItem icon={MembersOutline} label={t("pz-meetings:panel.participants")}>
      <div className="flex min-w-0 flex-col gap-2 px-2 py-1.5 text-body-xs-regular text-primary">
        {emptied === "people" ? (
          <span className="text-tertiary">{t("pz-meetings:panel.people_removed")}</span>
        ) : people.length === 0 ? (
          <span className="text-tertiary">{t("pz-meetings:panel.nobody")}</span>
        ) : (
          <ul className="flex flex-col gap-2">
            {people.map((person) => (
              <MeetingParticipant
                key={`${person.kind} ${person.email} ${person.name}`}
                person={person}
                displayName={person.user_id ? getUserDetails(person.user_id)?.display_name : undefined}
                outsideLabel={t("pz-meetings:panel.outside")}
                answersLabel={t("pz-meetings:panel.answers")}
              />
            ))}
          </ul>
        )}
        {more_people > 0 && (
          <span className="text-tertiary">{t("pz-meetings:panel.more", { count: more_people })}</span>
        )}
        {emptied === "answers" && <span className="text-tertiary">{t("pz-meetings:panel.answers_removed")}</span>}
      </div>
    </SidebarPropertyListItem>
  );
});
