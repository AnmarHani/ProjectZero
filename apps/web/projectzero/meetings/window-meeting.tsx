// SPDX-License-Identifier: AGPL-3.0-only

import { createContext, useContext, useEffect, useId, useState } from "react";
import { observer } from "mobx-react";
import { useParams } from "next/navigation";
import useSWR, { mutate } from "swr";
import { Tab, Tabs, TabsList } from "@makeplane/propel/components/tabs";
import { setToast } from "@plane/blocks/toast";
import { useTranslation } from "@plane/i18n";
import type { TIssue } from "@plane/types";
import { useCreateIssueToastActions } from "@/components/issues/create-issue-toast-action-items";
import type { TIssueModalContext } from "@/components/issues/issue-modal/context";
import { useUser } from "@/hooks/store/user";
import { meetingsService } from "@/projectzero/services/meetings.service";
import { taskTypesService } from "@/projectzero/services/task-types.service";
import { TaskTypePicker } from "@/projectzero/task-types/picker";
import { assignAfterCreate, selectedType } from "@/projectzero/task-types/selection";
import type { TSelection } from "@/projectzero/task-types/selection";
import { useProjectZero } from "@/projectzero/store/use-projectzero";
import { wallClock } from "@/projectzero/fields/time";
import { meetingDefaults } from "./defaults";
import { emptyDraft, hasProblems, inputOf, problemsOf } from "./draft";
import type { TDraft, TPart, TProblems } from "./draft";
import { MeetingInputs } from "./inputs";

/** What the New work item window makes. */
type TKind = "work_item" | "meeting";

type TWindowMeeting = {
  /** Starts the IDs of the block's inputs. */
  id: string;
  /** Only a new item can be made a Meeting here. One that is changed or copied has the section of its panel. */
  isNew: boolean;
  kind: TKind;
  setKind: (kind: TKind) => void;
  selection: TSelection;
  select: (selection: TSelection) => void;
  draft: TDraft;
  endEdited: boolean;
  problems: TProblems | null;
  change: (next: Partial<TDraft>) => void;
  /** Whether the block may be saved. Shows what is wrong when it may not, and goes to it if `focus`. */
  check: (projectId: string | null | undefined, focus: boolean) => boolean;
  /** Applies the selected task type or Meeting to the item Plane has just created. */
  save: TIssueModalContext["handleCreateUpdatePropertyValues"];
};

const WindowMeeting = createContext<TWindowMeeting | null>(null);
export const ProjectZeroWindowMeetingProvider = WindowMeeting.Provider;

/** The input that each part's problem is shown under, in the order of the block. */
const INPUTS: [TPart, string][] = [
  ["starts_at", "starts"],
  ["ends_at", "ends"],
  ["place", "place"],
  ["join_url", "link"],
];

/** The Meeting of the New work item window: kept beside the custom fields, checked with them and saved after them. */
export function useWindowMeeting(item: Partial<TIssue> = {}, startAsMeeting = false): TWindowMeeting {
  const { t } = useTranslation();
  const { workspaceSlug } = useParams();
  const toastActions = useCreateIssueToastActions();
  const { meetingRows } = useProjectZero();
  const { data: user } = useUser();
  const zone = user?.user_timezone || "UTC";
  const id = useId();
  // As the window was opened: Plane takes `sourceIssueId` away when a copy is saved.
  const [isNew] = useState(!item.id && !item.sourceIssueId);
  const [kind, setKind] = useState<TKind>(startAsMeeting ? "meeting" : "work_item");
  const [selection, select] = useState<TSelection>(null);
  const [draft, setDraft] = useState<TDraft>(() =>
    startAsMeeting ? meetingDefaults(new Date(), zone, item.target_date) : emptyDraft()
  );
  const [endEdited, setEndEdited] = useState(false);
  const [problems, setProblems] = useState<TProblems | null>(null);
  const isMeeting = (projectId: string | null | undefined) => isNew && kind === "meeting" && !!projectId;

  const resetMeeting = (nextKind: TKind) => {
    setDraft(nextKind === "meeting" ? meetingDefaults(new Date(), zone, item.target_date) : emptyDraft());
    setEndEdited(false);
    setProblems(null);
  };

  const change = (next: Partial<TDraft>) => {
    if ("ends_at" in next && !("starts_at" in next)) setEndEdited(true);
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

  const notSaved = (issueId: string, title: string, label: string) => {
    const open = toastActions({ workspaceSlug: workspaceSlug?.toString() ?? "", issueId }).find(
      ({ primary }) => primary
    );
    // Show this after Plane's own notification about the work item.
    setTimeout(() => setToast({ type: "error", title, actionItems: open && [{ ...open, label }] }));
  };

  const save: TWindowMeeting["save"] = async (created) => {
    const { issueId, projectId, isDraft } = created;
    if (!isNew || !projectId) return;
    // "Create more" starts with an ordinary task.
    select(null);
    if (kind === "work_item") {
      const result = await assignAfterCreate(selection, created, taskTypesService.assign);
      if (result === "failed") notSaved(issueId, t("pz-task-types:not_assigned"), t("pz-task-types:open"));
      return;
    }
    if (isDraft) return;
    const input = inputOf(draft);
    if (!input) return;
    try {
      meetingRows.saved(await meetingsService.write(issueId, input));
      created.onMeetingSave?.(true);
      resetMeeting("meeting");
      // The first Meeting the reader can see: the section of an item asks again whether there are any.
      void mutate((key) => typeof key === "string" && key.startsWith("pz-meetings-meta:"));
    } catch {
      created.onMeetingSave?.(false);
      notSaved(issueId, t("pz-meetings:window.not_saved"), t("pz-meetings:window.open"));
    }
  };

  return {
    id,
    isNew,
    kind,
    setKind: (nextKind) => {
      if (nextKind === kind) return;
      setKind(nextKind);
      resetMeeting(nextKind);
    },
    selection,
    select,
    draft,
    endEdited,
    problems,
    change,
    check,
    save,
  };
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
export function ProjectZeroMeetingSwitch({
  projectId,
  isDraft,
  disabled,
}: TShownProps & { isDraft: boolean; disabled: boolean }) {
  const { t } = useTranslation();
  const meeting = useWindowMeetingContext();
  const select = meeting?.select;
  const selection = meeting?.selection;
  useEffect(() => {
    if (selection && selection.projectId !== projectId) select?.(null);
  }, [selection, projectId, select]);
  if (!meeting?.isNew || !projectId || isDraft) return null;
  return (
    <>
      <div className="flex max-w-full shrink-0">
        <Tabs
          variant="contained"
          stretch="auto"
          value={meeting.kind}
          onValueChange={(kind: TKind) => {
            if (!disabled) meeting.setKind(kind);
          }}
        >
          <TabsList aria-label={t("pz-meetings:window.kind")}>
            <Tab value="work_item" label={t("pz-meetings:window.work_item")} disabled={disabled} />
            <Tab value="meeting" label={t("pz-meetings:window.meeting")} disabled={disabled} />
          </TabsList>
        </Tabs>
      </div>
      {meeting.kind === "work_item" && (
        <TaskTypePicker
          key={projectId}
          projectId={projectId}
          disabled={disabled}
          value={selectedType(meeting.selection, projectId)}
          onChange={(typeId) => meeting.select(typeId ? { projectId, typeId } : null)}
        />
      )}
    </>
  );
}

/** The window's title: "New meeting" while a Meeting is made, Plane's otherwise. */
export function ProjectZeroWindowTitle({ projectId, title }: TShownProps & { title: string }) {
  const { t } = useTranslation();
  const meeting = useWindowMeetingContext();
  const isMeeting = !!meeting?.isNew && meeting.kind === "meeting" && !!projectId;
  return isMeeting ? t("pz-meetings:window.title") : title;
}

/** The meeting dates replace Plane's date fields in the chips and the create payload. */
export function useWindowMeetingFields(projectId: string | null, isDraft: boolean) {
  const meeting = useWindowMeetingContext();
  const { data: user } = useUser();
  const active = meeting?.isNew && meeting.kind === "meeting" && projectId && !isDraft;
  const { data: meta } = useSWR(active && user?.id ? `pz-meetings-meta:${user.id}` : null, meetingsService.meta, {
    revalidateOnFocus: false,
    dedupingInterval: 60_000,
  });
  if (!active) return undefined;
  const zone = user?.user_timezone || "UTC";
  const dayOf = (moment: string | null) => (moment ? wallClock(new Date(moment), zone)[0] : null);
  return {
    start_date: dayOf(meeting.draft.starts_at),
    target_date: dayOf(meeting.draft.ends_at),
    ...(meta?.type_id && { type_id: meta.type_id }),
  };
}

/** The block of the Meeting, under the custom fields. Plane's start and due date chips follow it. */
export const ProjectZeroMeetingBlock = observer(function ProjectZeroMeetingBlock({
  active,
  disabled,
}: {
  active: boolean;
  disabled: boolean;
}) {
  const { t } = useTranslation();
  const meeting = useWindowMeetingContext();
  if (!meeting || !active) return null;
  return (
    <section aria-label={t("pz-meetings:panel.title")} className="flex flex-col gap-4 pt-5">
      <h3 className="text-body-sm-medium text-primary">{t("pz-meetings:panel.title")}</h3>
      <MeetingInputs
        id={meeting.id}
        draft={meeting.draft}
        problems={meeting.problems}
        disabled={disabled}
        keepEnd={meeting.endEdited}
        onChange={meeting.change}
      />
    </section>
  );
});
