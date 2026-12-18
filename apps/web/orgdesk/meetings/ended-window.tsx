// SPDX-License-Identifier: AGPL-3.0-only

import { useContext, useEffect, useState } from "react";
import { observer } from "mobx-react";
import { Button } from "@makeplane/propel/components/button";
import {
  Dialog,
  DialogActions,
  DialogBody,
  DialogContent,
  DialogDescription,
  DialogHeader,
  DialogHeading,
  DialogMain,
  DialogTitle,
} from "@makeplane/propel/components/dialog";
import { useTranslation } from "@plane/i18n";
import { generateWorkItemLink } from "@plane/utils";
import { useWorkspace } from "@/hooks/store/use-workspace";
import { useUser } from "@/hooks/store/user";
import { StoreContext } from "@/lib/store-context";
import { meetingEndedService } from "@/orgdesk/services/meeting-ended.service";
import type { TEndedMeeting } from "@/orgdesk/services/meeting-ended.service";
import { IssueService } from "@/services/issue";

/** What the reader said about a row: two that close the item, and one that stops the question for them. */
type TAnswered = "done" | "not_held" | "kept";

const items = new IssueService();

/** The question is asked once in each session of the browser tab, for each person. */
const askedKey = (userId: string) => `od-meetings-ended-asked:${userId}`;

const wasAsked = (userId: string): boolean => {
  try {
    return window.sessionStorage.getItem(askedKey(userId)) === "1";
  } catch {
    return false;
  }
};

const markAsked = (userId: string) => {
  try {
    window.sessionStorage.setItem(askedKey(userId), "1");
  } catch {
    // A browser that keeps nothing asks again on the next page load, which does no harm.
  }
};

/** "Tue, 15 Dec 2026, 10:00 to 10:30" in the reader's own time zone. */
const timeText = (meeting: TEndedMeeting, locale: string, timeZone: string): string =>
  new Intl.DateTimeFormat(locale, {
    numberingSystem: "latn",
    calendar: "gregory",
    weekday: "short",
    day: "numeric",
    month: "short",
    year: "numeric",
    hour: "numeric",
    minute: "2-digit",
    timeZone,
  }).formatRange(new Date(meeting.starts_at), new Date(meeting.ends_at));

/**
 * "Did these meetings take place?" (FR-33.30 to FR-33.34). It asks the server once a session, after sign-in, and opens
 * only when there is a Meeting to ask about. It shows no participant.
 */
export const OrgdeskMeetingsEndedRoot = observer(function OrgdeskMeetingsEndedRoot() {
  const { t, currentLocale } = useTranslation();
  const { data: user } = useUser();
  const { currentWorkspace, workspaces } = useWorkspace();
  const store = useContext(StoreContext);
  const [meetings, setMeetings] = useState<TEndedMeeting[]>([]);
  const [more, setMore] = useState(0);
  const [open, setOpen] = useState(false);
  const [answered, setAnswered] = useState<Record<string, TAnswered>>({});
  /** The row and the answer that is being saved. */
  const [busy, setBusy] = useState<{ id: string; answer: TAnswered }>();
  const [refused, setRefused] = useState<string>();
  // The pages of a person's own settings do not name the organization.
  const slug = (currentWorkspace ?? Object.values(workspaces ?? {})[0])?.slug;
  const userId = user?.id;
  const zone = user?.user_timezone || "UTC";

  useEffect(() => {
    if (!userId || !slug || wasAsked(userId)) return;
    let gone = false;
    const ask = async () => {
      // Nothing is asked when the server cannot be reached. The next session asks again.
      const found = await meetingEndedService.list().catch(() => undefined);
      if (gone || !found) return;
      markAsked(userId);
      if (!found.meetings.length) return;
      setMeetings(found.meetings);
      setMore(found.more);
      setOpen(true);
    };
    void ask();
    return () => {
      gone = true;
    };
  }, [userId, slug]);

  if (!open || !slug) return null;

  const left = meetings.filter((meeting) => !answered[meeting.item_id]);

  const settle = (meeting: TEndedMeeting, answer: TAnswered) => {
    const next = { ...answered, [meeting.item_id]: answer };
    setAnswered(next);
    if (meetings.every((row) => next[row.item_id])) setOpen(false);
  };

  /** Plane's own change of the status, made as the reader, so that the history names them (FR-33.32). */
  const close = async (meeting: TEndedMeeting, answer: "done" | "not_held") => {
    const stateId = answer === "done" ? meeting.done_state_id : meeting.not_held_state_id;
    if (!stateId) return;
    setBusy({ id: meeting.item_id, answer });
    setRefused(undefined);
    try {
      // An item that this page already shows is changed through its store, so that its lists move it at once.
      if (store.issue.issues.getIssueById(meeting.item_id))
        await store.issue.projectIssues.updateIssue(slug, meeting.project_id, meeting.item_id, { state_id: stateId });
      else await items.patchIssue(slug, meeting.project_id, meeting.item_id, { state_id: stateId });
      settle(meeting, answer);
    } catch {
      setRefused(meeting.item_id);
    } finally {
      setBusy(undefined);
    }
  };

  const keep = async (meeting: TEndedMeeting) => {
    setBusy({ id: meeting.item_id, answer: "kept" });
    setRefused(undefined);
    try {
      await meetingEndedService.answer(meeting.item_id, "keep_open");
      settle(meeting, "kept");
    } catch {
      setRefused(meeting.item_id);
    } finally {
      setBusy(undefined);
    }
  };

  /** "Ask me later", also when the window is closed another way: every row left is asked again a day later. */
  const later = () => {
    setOpen(false);
    for (const meeting of left) void meetingEndedService.answer(meeting.item_id, "later").catch(() => undefined);
  };

  return (
    <Dialog open onOpenChange={(isOpen) => !isOpen && later()}>
      <DialogContent size="sm">
        <DialogMain>
          <DialogHeader>
            <DialogHeading>
              <DialogTitle>{t("od-meetings:ended.title")}</DialogTitle>
              <DialogDescription>{t("od-meetings:ended.intro")}</DialogDescription>
            </DialogHeading>
          </DialogHeader>
          <DialogBody>
            <ul className="flex flex-col divide-y divide-subtle">
              {meetings.map((meeting) => {
                const answer = answered[meeting.item_id];
                const link = generateWorkItemLink({
                  workspaceSlug: slug,
                  projectId: meeting.project_id,
                  issueId: meeting.item_id,
                  projectIdentifier: meeting.project_identifier,
                  sequenceId: meeting.sequence_id,
                });
                const saving = busy?.id === meeting.item_id ? busy.answer : undefined;
                return (
                  <li key={meeting.item_id} className="flex flex-col gap-2 py-3">
                    <div className="flex min-w-0 flex-col gap-0.5">
                      <a
                        href={link}
                        target="_blank"
                        rel="noopener noreferrer"
                        className="truncate text-body-sm-medium text-primary hover:underline"
                      >
                        {meeting.name}
                      </a>
                      <span className="flex flex-wrap gap-x-2 text-body-xs-regular text-tertiary">
                        <span>{`${meeting.project_identifier}-${meeting.sequence_id}`}</span>
                        <span>{timeText(meeting, currentLocale, zone)}</span>
                      </span>
                      {meeting.no_show && (
                        <span className="text-body-xs-regular text-warning-primary">
                          {t(
                            meeting.no_show === "all"
                              ? "od-meetings:ended.no_show_all"
                              : "od-meetings:ended.no_show_some"
                          )}
                        </span>
                      )}
                    </div>
                    {answer ? (
                      <p role="status" className="text-body-xs-regular text-secondary">
                        {t(`od-meetings:ended.answered.${answer}`)}
                      </p>
                    ) : (
                      <div className="flex flex-wrap gap-2">
                        {meeting.done_state_id && (
                          <Button
                            variant="primary"
                            size="sm"
                            stretch="auto"
                            label={t("od-meetings:ended.done")}
                            disabled={!!busy && saving !== "done"}
                            loading={saving === "done"}
                            onClick={() => void close(meeting, "done")}
                          />
                        )}
                        {meeting.not_held_state_id && (
                          <Button
                            variant="secondary"
                            size="sm"
                            stretch="auto"
                            label={t("od-meetings:ended.not_held")}
                            disabled={!!busy && saving !== "not_held"}
                            loading={saving === "not_held"}
                            onClick={() => void close(meeting, "not_held")}
                          />
                        )}
                        <Button
                          variant="secondary"
                          size="sm"
                          stretch="auto"
                          label={t("od-meetings:ended.keep_open")}
                          disabled={!!busy && saving !== "kept"}
                          loading={saving === "kept"}
                          onClick={() => void keep(meeting)}
                        />
                      </div>
                    )}
                    {refused === meeting.item_id && (
                      <p role="alert" className="text-body-xs-regular text-danger-primary">
                        {t("od-meetings:ended.not_saved")}
                      </p>
                    )}
                  </li>
                );
              })}
            </ul>
            {more > 0 && (
              <p className="pt-2 text-body-xs-regular text-tertiary">{t("od-meetings:ended.more", { count: more })}</p>
            )}
          </DialogBody>
        </DialogMain>
        <DialogActions>
          <Button
            variant="secondary"
            size="md"
            stretch="auto"
            label={t("od-meetings:ended.later")}
            disabled={!!busy}
            onClick={later}
          />
        </DialogActions>
      </DialogContent>
    </Dialog>
  );
});
