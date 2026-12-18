// SPDX-License-Identifier: AGPL-3.0-only

import { useId, useState } from "react";
import type { FormEvent } from "react";
import { observer } from "mobx-react";
import { Button } from "@makeplane/propel/components/button";
import { InputField } from "@makeplane/propel/components/input-field";
import { useTranslation } from "@plane/i18n";
import { useBrand } from "@plane/utils";
import { useUser } from "@/hooks/store/user";
import type { TFormQuestion } from "@/orgdesk/components/forms/types";
import { DateInput } from "@/orgdesk/fields/inputs/date-time";
import { LinkInput } from "@/orgdesk/fields/inputs/link";
import { TypedInput } from "@/orgdesk/fields/inputs/typed";
import type { TOdError } from "@/orgdesk/services/od-api.service";
import { meetingsService } from "@/orgdesk/services/meetings.service";
import type { TMeeting } from "@/orgdesk/services/meetings.service";
import {
  draftOf,
  hasProblems,
  LONGEST_EMAIL,
  LONGEST_NAME,
  LONGEST_PLACE,
  MOST_PEOPLE,
  newKey,
  problemsFrom,
  problemsOf,
  withStart,
} from "./draft";
import type { TDraft, TPersonDraft, TProblems } from "./draft";

type Props = {
  meeting: TMeeting;
  onSaved: (meeting: TMeeting) => void;
  /** Calendly took the Meeting over while the form was open. */
  onTakenOver: () => void;
  onClose: () => void;
};

const asQuestion = (id: string, label: string, type: TFormQuestion["type"], required = false): TFormQuestion => ({
  field_id: id,
  type,
  label: { en: label, ar: label },
  help: { en: "", ar: "" },
  required,
  options: [],
});

/** The form that changes a Meeting typed in here, in place of its rows (FR-33.3). */
export const OrgdeskMeetingEdit = observer(function OrgdeskMeetingEdit({
  meeting,
  onSaved,
  onTakenOver,
  onClose,
}: Props) {
  const { t, currentLocale } = useTranslation();
  const { product_name } = useBrand();
  const { data: user } = useUser();
  const zone = user?.user_timezone || "UTC";
  const formId = useId();
  const [draft, setDraft] = useState<TDraft>(() => draftOf(meeting));
  const [problems, setProblems] = useState<TProblems | null>(null);
  const [saving, setSaving] = useState(false);
  const [failure, setFailure] = useState<string | null>(null);

  const text = (code: string | undefined) => code && t(`od-meetings:edit.error.${code}`);
  const change = (next: Partial<TDraft>) => {
    const changed = { ...draft, ...next };
    setDraft(changed);
    // Once a save was tried, what is wrong follows what is typed.
    if (problems) setProblems(problemsOf(changed));
  };
  const changePerson = (key: string, next: Partial<TPersonDraft>) =>
    change({ people: draft.people.map((person) => (person.key === key ? { ...person, ...next } : person)) });

  const save = async (event: FormEvent) => {
    event.preventDefault();
    const found = problemsOf(draft);
    setProblems(found);
    setFailure(null);
    if (hasProblems(found) || !draft.starts_at || !draft.ends_at) return;
    setSaving(true);
    try {
      const saved = await meetingsService.write(meeting.item_id, {
        starts_at: draft.starts_at,
        ends_at: draft.ends_at,
        place: draft.place.trim(),
        join_url: draft.join_url.trim(),
        people: draft.people.map(({ name, email }) => ({ name: name.trim(), email: email.trim() })),
      });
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

  const shown = problems ?? { person: {} };
  const common = { compact: false as const, language: currentLocale, disabled: saving };
  return (
    <form id={formId} noValidate onSubmit={(event) => void save(event)} className="flex flex-col gap-4 py-1">
      <DateInput
        {...common}
        withTime
        id={`${formId}-starts`}
        label={t("od-meetings:panel.starts")}
        field={asQuestion(`${formId}-starts`, t("od-meetings:panel.starts"), "datetime", true)}
        value={draft.starts_at}
        onChange={(value) => change(withStart(draft, typeof value === "string" ? value : null))}
        error={text(shown.starts_at)}
      />
      <DateInput
        {...common}
        withTime
        id={`${formId}-ends`}
        label={t("od-meetings:panel.ends")}
        field={asQuestion(`${formId}-ends`, t("od-meetings:panel.ends"), "datetime", true)}
        value={draft.ends_at}
        onChange={(value) => change({ ends_at: typeof value === "string" ? value : null })}
        error={text(shown.ends_at)}
      />
      <p className="text-caption-sm-regular text-tertiary">
        {t("od-meetings:panel.time_zone", { zone: `\u2068${zone}\u2069` })} {t("od-meetings:edit.dates_follow")}
      </p>
      <TypedInput
        {...common}
        id={`${formId}-place`}
        label={t("od-meetings:panel.place")}
        field={asQuestion(`${formId}-place`, t("od-meetings:panel.place"), "text")}
        maxLength={LONGEST_PLACE}
        value={draft.place}
        onChange={(value) => change({ place: typeof value === "string" ? value : "" })}
        error={text(shown.place)}
      />
      <LinkInput
        {...common}
        id={`${formId}-link`}
        label={t("od-meetings:panel.join_link")}
        field={asQuestion(`${formId}-link`, t("od-meetings:panel.join_link"), "link")}
        value={draft.join_url}
        onChange={(value) => change({ join_url: typeof value === "string" ? value : "" })}
        error={text(shown.join_url)}
      />
      <fieldset className="flex min-w-0 flex-col gap-2" disabled={saving}>
        <legend className="mb-1.5 text-body-xs-medium text-primary">{t("od-meetings:panel.participants")}</legend>
        {draft.people.length > 0 && (
          <ul className="flex flex-col gap-2">
            {draft.people.map(({ key, name, email }) => (
              <li key={key} className="flex flex-col gap-2 rounded-md border border-subtle p-2">
                <InputField
                  size="lg"
                  orientation="vertical"
                  label={t("od-meetings:edit.name")}
                  required
                  maxLength={LONGEST_NAME}
                  dir={name ? "auto" : undefined}
                  value={name}
                  error={text(shown.person[key]?.name)}
                  onChange={(event) => changePerson(key, { name: event.target.value })}
                />
                <InputField
                  size="lg"
                  orientation="vertical"
                  type="email"
                  inputMode="email"
                  autoComplete="off"
                  label={t("od-meetings:edit.email")}
                  maxLength={LONGEST_EMAIL}
                  dir="ltr"
                  value={email}
                  error={text(shown.person[key]?.email)}
                  onChange={(event) => changePerson(key, { email: event.target.value })}
                />
                <div className="flex justify-end">
                  <Button
                    variant="ghost"
                    size="sm"
                    stretch="auto"
                    label={t("common.remove")}
                    disabled={saving}
                    onClick={() => change({ people: draft.people.filter((person) => person.key !== key) })}
                  />
                </div>
              </li>
            ))}
          </ul>
        )}
        {shown.people && (
          <span role="alert" className="text-body-2xs-regular text-danger-primary">
            {text(shown.people)}
          </span>
        )}
        <div>
          <Button
            variant="secondary"
            size="sm"
            stretch="auto"
            label={t("od-meetings:edit.add_person")}
            disabled={saving || draft.people.length >= MOST_PEOPLE}
            onClick={() => change({ people: [...draft.people, { key: newKey(), name: "", email: "" }] })}
          />
        </div>
        <p className="text-caption-sm-regular text-tertiary">
          {t("od-meetings:edit.outside_people", { product: product_name })}
        </p>
      </fieldset>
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
});
