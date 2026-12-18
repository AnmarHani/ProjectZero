// SPDX-License-Identifier: AGPL-3.0-only

import { useId, useState } from "react";
import type { FormEvent } from "react";
import { Button } from "@makeplane/propel/components/button";
import { useTranslation } from "@plane/i18n";
import type { TOdError } from "@/orgdesk/services/od-api.service";
import { meetingsService } from "@/orgdesk/services/meetings.service";
import type { TMeeting } from "@/orgdesk/services/meetings.service";
import { draftOf, hasProblems, inputOf, problemsFrom, problemsOf } from "./draft";
import type { TDraft, TProblems } from "./draft";
import { MeetingInputs } from "./inputs";

type Props = {
  meeting: TMeeting;
  onSaved: (meeting: TMeeting) => void;
  /** Calendly took the Meeting over while the form was open. */
  onTakenOver: () => void;
  onClose: () => void;
};

/** The form that changes a Meeting typed in here, in place of its rows (FR-33.3). */
export function OrgdeskMeetingEdit({ meeting, onSaved, onTakenOver, onClose }: Props) {
  const { t } = useTranslation();
  const formId = useId();
  const [draft, setDraft] = useState<TDraft>(() => draftOf(meeting));
  const [problems, setProblems] = useState<TProblems | null>(null);
  const [saving, setSaving] = useState(false);
  const [failure, setFailure] = useState<string | null>(null);

  const change = (next: Partial<TDraft>) => {
    const changed = { ...draft, ...next };
    setDraft(changed);
    // Once a save was tried, what is wrong follows what is typed.
    if (problems) setProblems(problemsOf(changed));
  };

  const save = async (event: FormEvent) => {
    event.preventDefault();
    const found = problemsOf(draft);
    setProblems(found);
    setFailure(null);
    const input = inputOf(draft);
    if (hasProblems(found) || !input) return;
    setSaving(true);
    try {
      const saved = await meetingsService.write(meeting.item_id, input);
      onSaved(saved);
    } catch (error) {
      const { code, message, details } = error as TOdError;
      if (code === "set_in_calendly") return onTakenOver();
      if (code === "invalid_meeting") setProblems(problemsFrom(details.fields, draft.people));
      else setFailure(message || t("od-meetings:edit.not_saved"));
    } finally {
      setSaving(false);
    }
  };

  return (
    <form id={formId} noValidate onSubmit={(event) => void save(event)} className="flex flex-col gap-4 py-1">
      <MeetingInputs id={formId} draft={draft} problems={problems} disabled={saving} onChange={change} />
      {failure && (
        <p role="alert" className="text-body-xs-regular text-danger-primary">
          {failure}
        </p>
      )}
      <div className="flex flex-wrap justify-end gap-2">
        <Button
          variant="secondary"
          size="sm"
          stretch="auto"
          label={t("common.discard")}
          disabled={saving}
          onClick={onClose}
        />
        <Button
          variant="primary"
          size="sm"
          stretch="auto"
          type="submit"
          label={t("od-meetings:edit.save")}
          loading={saving}
        />
      </div>
    </form>
  );
}
