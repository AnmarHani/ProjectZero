// SPDX-License-Identifier: AGPL-3.0-only

import { observer } from "mobx-react";
import { Button } from "@makeplane/propel/components/button";
import { InputField } from "@makeplane/propel/components/input-field";
import { useTranslation } from "@plane/i18n";
import { useBrand } from "@plane/utils";
import { useUser } from "@/hooks/store/user";
import type { TFormQuestion } from "@/projectzero/components/forms/types";
import { DateInput } from "@/projectzero/fields/inputs/date-time";
import { LinkInput } from "@/projectzero/fields/inputs/link";
import { TypedInput } from "@/projectzero/fields/inputs/typed";
import { LONGEST_EMAIL, LONGEST_NAME, LONGEST_PLACE, MOST_PEOPLE, newKey, withStart } from "./draft";
import type { TDraft, TPersonDraft, TProblems } from "./draft";

type Props = {
  /** Starts the IDs of the inputs, so that two forms on one page do not share them. */
  id: string;
  draft: TDraft;
  /** What is wrong, once a save was tried. */
  problems: TProblems | null;
  disabled: boolean;
  keepEnd?: boolean;
  onChange: (next: Partial<TDraft>) => void;
};

const asQuestion = (id: string, label: string, type: TFormQuestion["type"], required = false): TFormQuestion => ({
  field_id: id,
  type,
  label: { en: label, ar: label },
  help: { en: "", ar: "" },
  required,
  options: [],
});

/** The time, place, join link and participants of a Meeting typed in here, for the section and for the New work item
 * window. The inputs are those of the custom fields. */
export const MeetingInputs = observer(function MeetingInputs({
  id,
  draft,
  problems,
  disabled,
  keepEnd,
  onChange: change,
}: Props) {
  const { t, currentLocale } = useTranslation();
  const { product_name } = useBrand();
  const { data: user } = useUser();
  const zone = user?.user_timezone || "UTC";

  const text = (code: string | undefined) => code && t(`pz-meetings:edit.error.${code}`);
  const changePerson = (key: string, next: Partial<TPersonDraft>) =>
    change({ people: draft.people.map((person) => (person.key === key ? { ...person, ...next } : person)) });

  const shown = problems ?? { person: {} };
  const common = { compact: false as const, language: currentLocale, disabled };
  return (
    <>
      <DateInput
        {...common}
        withTime
        id={`${id}-starts`}
        label={t("pz-meetings:panel.starts")}
        field={asQuestion(`${id}-starts`, t("pz-meetings:panel.starts"), "datetime", true)}
        value={draft.starts_at}
        onChange={(value) => change(withStart(draft, typeof value === "string" ? value : null, keepEnd))}
        error={text(shown.starts_at)}
      />
      <DateInput
        {...common}
        withTime
        id={`${id}-ends`}
        label={t("pz-meetings:panel.ends")}
        field={asQuestion(`${id}-ends`, t("pz-meetings:panel.ends"), "datetime", true)}
        value={draft.ends_at}
        onChange={(value) => change({ ends_at: typeof value === "string" ? value : null })}
        error={text(shown.ends_at)}
      />
      <p className="text-caption-sm-regular text-tertiary">
        {t("pz-meetings:panel.time_zone", { zone: `\u2068${zone}\u2069` })} {t("pz-meetings:edit.dates_follow")}
      </p>
      <TypedInput
        {...common}
        id={`${id}-place`}
        label={t("pz-meetings:panel.place")}
        field={asQuestion(`${id}-place`, t("pz-meetings:panel.place"), "text")}
        maxLength={LONGEST_PLACE}
        value={draft.place}
        onChange={(value) => change({ place: typeof value === "string" ? value : "" })}
        error={text(shown.place)}
      />
      <LinkInput
        {...common}
        id={`${id}-link`}
        label={t("pz-meetings:panel.join_link")}
        field={asQuestion(`${id}-link`, t("pz-meetings:panel.join_link"), "link")}
        value={draft.join_url}
        onChange={(value) => change({ join_url: typeof value === "string" ? value : "" })}
        error={text(shown.join_url)}
      />
      <fieldset className="flex min-w-0 flex-col gap-2" disabled={disabled}>
        <legend className="mb-1.5 text-body-xs-medium text-primary">{t("pz-meetings:panel.participants")}</legend>
        {draft.people.length > 0 && (
          <ul className="flex flex-col gap-2">
            {draft.people.map(({ key, name, email }) => (
              <li key={key} className="flex flex-col gap-2 rounded-md border border-subtle p-2">
                <InputField
                  size="lg"
                  orientation="vertical"
                  label={t("pz-meetings:edit.name")}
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
                  label={t("pz-meetings:edit.email")}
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
                    disabled={disabled}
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
            label={t("pz-meetings:edit.add_person")}
            disabled={disabled || draft.people.length >= MOST_PEOPLE}
            onClick={() => change({ people: [...draft.people, { key: newKey(), name: "", email: "" }] })}
          />
        </div>
        <p className="text-caption-sm-regular text-tertiary">
          {t("pz-meetings:edit.outside_people", { product: product_name })}
        </p>
      </fieldset>
    </>
  );
});
