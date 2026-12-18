// SPDX-License-Identifier: AGPL-3.0-only

import { createContext, useContext, useId, useState } from "react";
import { observer } from "mobx-react";
import { useParams } from "next/navigation";
import { useFormContext } from "react-hook-form";
import { mutate } from "swr";
import { Tab, Tabs, TabsList } from "@makeplane/propel/components/tabs";
import { setToast } from "@plane/blocks/toast";
import { useTranslation } from "@plane/i18n";
import type { TIssue } from "@plane/types";
import { useCreateIssueToastActions } from "@/components/issues/create-issue-toast-action-items";
import type { TIssueModalContext } from "@/components/issues/issue-modal/context";
import { useUser } from "@/hooks/store/user";
import { meetingsService } from "@/orgdesk/services/meetings.service";
import { useOrgdesk } from "@/orgdesk/store/use-orgdesk";
import { emptyDraft, hasProblems, inputOf, problemsOf } from "./draft";
import type { TDraft, TPart, TProblems } from "./draft";
import { MeetingInputs } from "./inputs";

/** What the New work item window makes (design-ui 8.24). */
type TKind = "work_item" | "meeting";

type TWindowMeeting = {
  /** Starts the IDs of the block's inputs. */
  id: string;
  /** Only a new item can be made a Meeting here. One that is changed or copied has the section of its panel. */
  isNew: boolean;
  kind: TKind;
  setKind: (kind: TKind) => void;
  draft: TDraft;
  problems: TProblems | null;
  change: (next: Partial<TDraft>) => void;
  /** Whether the block may be saved. Shows what is wrong when it may not, and goes to it if `focus`. */
  check: (projectId: string | null | undefined, focus: boolean) => boolean;
  /** Makes the item Plane has just made a Meeting. */
  save: (props: { issueId: string; projectId: string; isDraft?: boolean }) => Promise<void>;
};

const WindowMeeting = createContext<TWindowMeeting | null>(null);
export const OrgdeskWindowMeetingProvider = WindowMeeting.Provider;

/** The input that each part's problem is shown under, in the order of the block. */
const INPUTS: [TPart, string][] = [
  ["starts_at", "starts"],
  ["ends_at", "ends"],
  ["place", "place"],
  ["join_url", "link"],
];

/** The Meeting of the New work item window: kept beside the custom fields, checked with them and saved after them. */
export function useWindowMeeting(item: Partial<TIssue> = {}): TWindowMeeting {
  const { t } = useTranslation();
  const { workspaceSlug } = useParams();
  const toastActions = useCreateIssueToastActions();
  const { meetingRows } = useOrgdesk();
  const id = useId();
  // As the window was opened: Plane takes `sourceIssueId` away when a copy is saved.
  const [isNew] = useState(!item.id && !item.sourceIssueId);
  const [kind, setKind] = useState<TKind>("work_item");
  const [draft, setDraft] = useState<TDraft>(emptyDraft);
  const [problems, setProblems] = useState<TProblems | null>(null);
  const isMeeting = (projectId: string | null | undefined) => isNew && kind === "meeting" && !!projectId;

  const change = (next: Partial<TDraft>) => {
    const changed = { ...draft, ...next };
    setDraft(changed);
    // Once a save was tried, what is wrong follows what is typed.
    if (problems) setProblems(problemsOf(changed));
  };

  const check: TWindowMeeting["check"] = (projectId, focus) => {
    if (!isMeeting(projectId)) return true;
    const found = problemsOf(draft);
    setProblems(found);
    if (!hasProblems(found)) return true;
    const first = INPUTS.find(([part]) => found[part]);
    if (first && focus) setTimeout(() => document.getElementById(`${id}-${first[1]}`)?.focus());
    return false;
  };

  const save: TWindowMeeting["save"] = async ({ issueId, projectId, isDraft }) => {
    const input = inputOf(draft);
    // A draft is in another table, which has no Meetings.
    if (!isMeeting(projectId) || isDraft || !input) return;
    // "Create more" starts the next one empty, as Plane's own fields.
    setDraft(emptyDraft());
    setProblems(null);
    try {
      meetingRows.saved(await meetingsService.write(issueId, input));
      // The first Meeting the reader can see: the section of an item asks again whether there are any.
      void mutate((key) => typeof key === "string" && key.startsWith("od-meetings-meta:"));
    } catch {
      const open = toastActions({ workspaceSlug: workspaceSlug?.toString() ?? "", issueId }).find(
        ({ primary }) => primary
      );
      // After Plane's own message about the item, which would lie over this one.
      setTimeout(() =>
        setToast({
          type: "error",
          title: t("od-meetings:window.not_saved"),
          actionItems: open && [{ ...open, label: t("od-meetings:window.open") }],
        })
      );
    }
  };

  return { id, isNew, kind, setKind, draft, problems, change, check, save };
}

/** Plane's check and save of the window, with the Meeting's after the custom fields'. */
export function withMeeting(fields: Partial<TIssueModalContext>, meeting: TWindowMeeting): Partial<TIssueModalContext> {
  return {
    ...fields,
    handlePropertyValuesValidation: (props) => {
      const fieldsAreRight = fields.handlePropertyValuesValidation?.(props) ?? true;
      // Both show what is wrong. The fields come first in the window, so the focus goes to theirs first.
      const meetingIsRight = meeting.check(props.projectId, fieldsAreRight);
      return fieldsAreRight && meetingIsRight;
    },
    handleCreateUpdatePropertyValues: async (props) => {
      await fields.handleCreateUpdatePropertyValues?.(props);
      await meeting.save(props);
    },
  };
}

const useWindowMeetingContext = () => useContext(WindowMeeting);

type TShownProps = {
  projectId: string | null | undefined;
};

/** "Work item | Meeting", beside Plane's project chip, for a new item of a project. */
export function OrgdeskMeetingSwitch({ projectId }: TShownProps) {
  const { t } = useTranslation();
  const meeting = useWindowMeetingContext();
  if (!meeting?.isNew || !projectId) return null;
  return (
    <Tabs
      variant="contained"
      stretch="auto"
      value={meeting.kind}
      onValueChange={(kind: TKind) => meeting.setKind(kind)}
    >
      <TabsList aria-label={t("od-meetings:window.kind")}>
        <Tab value="work_item" label={t("od-meetings:window.work_item")} />
        <Tab value="meeting" label={t("od-meetings:window.meeting")} />
      </TabsList>
    </Tabs>
  );
}

/** The window's title: "New meeting" while a Meeting is made, Plane's otherwise. */
export function OrgdeskWindowTitle({ projectId, title }: TShownProps & { title: string }) {
  const { t } = useTranslation();
  const meeting = useWindowMeetingContext();
  const isMeeting = !!meeting?.isNew && meeting.kind === "meeting" && !!projectId;
  return isMeeting ? t("od-meetings:window.title") : title;
}

/** The day of a moment in the person's time zone, as Plane's date chips keep it. */
const dayIn = (moment: string, zone: string) =>
  new Intl.DateTimeFormat("en-CA", { timeZone: zone, year: "numeric", month: "2-digit", day: "2-digit" }).format(
    new Date(moment)
  );

/** The block of the Meeting, under the custom fields. Plane's start and due date chips follow it (FR-33.5). */
export const OrgdeskWindowMeeting = observer(function OrgdeskWindowMeeting({
  projectId,
  disabled,
}: TShownProps & { disabled: boolean }) {
  const { t } = useTranslation();
  const meeting = useWindowMeetingContext();
  const { setValue } = useFormContext<TIssue>();
  const { data: user } = useUser();
  if (!meeting?.isNew || meeting.kind !== "meeting" || !projectId) return null;

  const zone = user?.user_timezone || "UTC";
  const change = (next: Partial<TDraft>) => {
    meeting.change(next);
    const { starts_at: starts = meeting.draft.starts_at, ends_at: ends = meeting.draft.ends_at } = next;
    // The window never shows two different days. A chip changed by hand is put back when the Meeting is saved.
    if (starts) setValue("start_date", dayIn(starts, zone), { shouldDirty: true });
    if (ends) setValue("target_date", dayIn(ends, zone), { shouldDirty: true });
  };
  return (
    <section aria-label={t("od-meetings:panel.title")} className="flex flex-col gap-4 pt-5">
      <h3 className="text-body-sm-medium text-primary">{t("od-meetings:panel.title")}</h3>
      <MeetingInputs
        id={meeting.id}
        draft={meeting.draft}
        problems={meeting.problems}
        disabled={disabled}
        onChange={change}
      />
    </section>
  );
});
