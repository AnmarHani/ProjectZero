// SPDX-License-Identifier: AGPL-3.0-only

import { useId, useLayoutEffect, useRef, useState } from "react";
import type { FormEvent } from "react";
import { Button } from "@makeplane/propel/components/button";
import { useTranslation } from "@plane/i18n";
import type { TPzError } from "@/projectzero/services/pz-api.service";
import { meetingsService } from "@/projectzero/services/meetings.service";
import type { TMeeting } from "@/projectzero/services/meetings.service";
import { draftOf, editOf, hasProblems, problemsFrom, problemsOf } from "./draft";
import type { TDraft, TProblems } from "./draft";
import { MeetingInputs } from "./inputs";

type Props = {
  meeting: TMeeting;
  onSaved: (meeting: TMeeting) => void;
  /** Calendly took the Meeting over while the form was open. */
  onTakenOver: () => void;
  onAccessChanged: (missing: boolean) => void;
  onClose: () => void;
};

/** The form that changes a Meeting typed in here, in place of its rows. */
export function ProjectZeroMeetingEdit({ meeting, onSaved, onTakenOver, onAccessChanged, onClose }: Props) {
  const { t } = useTranslation();
  const formId = useId();
  const [original] = useState(() => draftOf(meeting));
  const [draft, setDraft] = useState<TDraft>(original);
  const mounted = useRef(true);
  useLayoutEffect(() => {
    mounted.current = true;
    return () => {
      mounted.current = false;
    };
  }, []);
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
    const input = editOf(draft, original);
    if (hasProblems(found) || !input) return;
    if (!Object.keys(input).length) return onClose();
    setSaving(true);
    try {
      const saved = await meetingsService.write(meeting.item_id, input);
      if (mounted.current) onSaved(saved);
    } catch (error) {
      if (!mounted.current) return;
      const { code, message, details } = error as TPzError;
      if (code === "not_found" || code === "forbidden") return onAccessChanged(code === "not_found");
      if (code === "set_in_calendly") return onTakenOver();
      if (code === "invalid_meeting") setProblems(problemsFrom(details.fields, draft.people));
      else setFailure(message || t("pz-meetings:edit.not_saved"));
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
          label={t("pz-meetings:edit.save")}
          loading={saving}
        />
      </div>
    </form>
  );
}
