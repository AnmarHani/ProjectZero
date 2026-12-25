// Copyright (c) 2023-present Plane Software, Inc. and contributors
// SPDX-License-Identifier: AGPL-3.0-only
// See the LICENSE file for details.

import { useState } from "react";
import Link from "next/link";
import { v4 as uuid } from "uuid";
import { Button } from "@makeplane/propel/components/button";
import { InputField } from "@makeplane/propel/components/input-field";
import { useTranslation } from "@plane/i18n";
import { MeetingNotes } from "@/projectzero/meetings/notes";
import { rangeText } from "@/projectzero/meetings/times";
import { isJoinLink } from "@/projectzero/meetings/web-address";
import { DayField } from "@/projectzero/components/day-field";
import { TimeSelect } from "@/projectzero/fields/inputs/time-select";
import { calendarService, type MeetingRow, type Person } from "./calendar.service";
import { CalendarDialog, PickPerson, useAction } from "./dialogs";
import { defaultStart, editable, instant, localInput, shiftEnd, validLink } from "./editor";

type Props = {
  row?: MeetingRow;
  zone: string;
  date: string;
  workspaceSlug: string;
  onClose: () => void;
  onSaved: (row?: MeetingRow) => void;
};

export function MeetingDialog(props: Props) {
  const { t, currentLocale } = useTranslation();
  const { row, zone, workspaceSlug, onClose, onSaved } = props;
  const [mode, setMode] = useState<"view" | "edit" | "delete">("view");
  const { run, error, busy } = useAction();
  if (!row || (mode === "edit" && editable(row))) return <Editor {...props} />;
  if (mode === "delete" && editable(row))
    return (
      <CalendarDialog
        title={t("pz-calendar:remove_title")}
        error={error}
        busy={busy}
        onClose={() => setMode("view")}
        actions={
          <Button
            variant="danger-outline"
            size="md"
            stretch="auto"
            label={t("common.delete")}
            loading={busy}
            onClick={() =>
              void run(async () => {
                await calendarService.remove(row.id);
                onSaved();
              })
            }
          />
        }
      >
        <p>{t("pz-calendar:remove_hint", { title: `\u2068${row.title}\u2069` })}</p>
      </CalendarDialog>
    );
  const attendees = row.attendees.map((person) => person.name);
  const details = [
    [t("pz-calendar:host"), row.host?.name],
    [
      t("pz-calendar:attendees"),
      attendees.length ? new Intl.ListFormat(currentLocale).format(attendees) : t("pz-calendar:none"),
    ],
    [t("pz-calendar:place"), row.place],
    [t("pz-calendar:source"), row.source === "calendly" ? "Calendly" : t("pz-calendar:manual")],
  ];
  return (
    <CalendarDialog
      title={row.title}
      error=""
      busy={false}
      onClose={onClose}
      actions={
        editable(row) && (
          <>
            <Button
              variant="danger-outline"
              size="md"
              stretch="auto"
              label={t("common.delete")}
              onClick={() => setMode("delete")}
            />
            <Button
              variant="primary"
              size="md"
              stretch="auto"
              label={t("common.edit")}
              onClick={() => setMode("edit")}
            />
          </>
        )
      }
    >
      {row.cancelled && <p className="text-danger-primary">{t("pz-calendar:cancelled")}</p>}
      <p className="text-body-sm-medium text-primary">
        {rangeText(row.starts_at, row.ends_at, currentLocale, zone)} · <bdi>{zone}</bdi>
      </p>
      <dl className="grid grid-cols-[auto_minmax(0,1fr)] gap-x-4 gap-y-3">
        {details.map(
          ([label, value]) =>
            value && (
              <div className="contents" key={label}>
                <dt>{label}</dt>
                <dd className="text-primary">
                  <bdi>{value}</bdi>
                </dd>
              </div>
            )
        )}
        {row.join_url && (
          <>
            <dt>{t("pz-calendar:join")}</dt>
            <dd>
              {isJoinLink(row.join_url) && !row.cancelled ? (
                <a
                  href={row.join_url}
                  target="_blank"
                  rel="noopener noreferrer"
                  className="text-accent-primary underline"
                >
                  <bdi>{row.join_url}</bdi>
                </a>
              ) : (
                <bdi>{row.join_url}</bdi>
              )}
            </dd>
          </>
        )}
      </dl>
      {row.item_key && (
        <Link
          href={`/${workspaceSlug}/browse/${encodeURIComponent(row.item_key)}/`}
          className="text-accent-primary underline"
        >
          {t("pz-calendar:open_item", { key: row.item_key })}
        </Link>
      )}
      <MeetingNotes meetingId={row.id} workspaceSlug={workspaceSlug} />
    </CalendarDialog>
  );
}

function Editor({ row, zone, date, onClose, onSaved }: Props) {
  const { t } = useTranslation();
  const [id] = useState(() => row?.id ?? uuid());
  const [title, setTitle] = useState(row?.title ?? "");
  const [start, setStart] = useState(() =>
    row ? localInput(row.starts_at, zone) : defaultStart(date, zone, new Date())
  );
  const [end, setEnd] = useState(() => (row ? localInput(row.ends_at, zone) : shiftEnd("", "", start, zone)));
  const [place, setPlace] = useState(row?.place ?? "");
  const [link, setLink] = useState(row?.join_url ?? "");
  const [people, setPeople] = useState<Person[]>(() => row?.attendees.filter((p): p is Person => !!p.id) ?? []);
  const { busy, run, error } = useAction();
  const from = instant(start, zone, row?.starts_at);
  const to = instant(end, zone, row?.ends_at);
  const badTime = !from || !to;
  const order = from && to && Date.parse(from) >= Date.parse(to);
  const tooLong = from && to && Date.parse(to) - Date.parse(from) > 7 * 86400000;
  const badLink = !validLink(link.trim());
  const ready = !!title.trim() && !badTime && !order && !tooLong && !badLink;
  const save = () => {
    if (!ready || !from || !to) return;
    const input = {
      id,
      title: title.trim(),
      starts_at: from,
      ends_at: to,
      place: place.trim(),
      join_url: link.trim(),
      attendee_ids: people.map((p) => p.id),
    };
    void run(async () => onSaved(await (row ? calendarService.edit(input) : calendarService.create(input))));
  };
  const field = { size: "lg", orientation: "vertical", disabled: busy } as const;
  return (
    <CalendarDialog
      title={t(row ? "pz-calendar:edit" : "pz-calendar:new")}
      onClose={onClose}
      busy={busy}
      error={error}
      onSubmit={save}
      actions={
        <Button
          variant="primary"
          size="md"
          stretch="auto"
          type="submit"
          label={t(row ? "save" : "pz-calendar:create")}
          disabled={!ready}
          loading={busy}
        />
      }
    >
      <InputField
        {...field}
        label={t("pz-calendar:subject")}
        required
        maxLength={255}
        dir="auto"
        value={title}
        onChange={(e) => setTitle(e.target.value)}
      />
      <div className="grid min-w-0 gap-3 sm:grid-cols-2">
        <MomentField
          label={t("pz-calendar:start")}
          value={start}
          disabled={busy}
          onChange={(next) => {
            setEnd(shiftEnd(start, end, next, zone));
            setStart(next);
          }}
        />
        <MomentField
          label={t("pz-calendar:end")}
          value={end}
          disabled={busy}
          onChange={setEnd}
          error={order ? t("pz-calendar:order") : tooLong ? t("pz-calendar:too_long") : undefined}
        />
      </div>
      <p className="text-body-xs-regular text-tertiary">{t("pz-calendar:zone", { zone })}</p>
      {badTime && (
        <p role="alert" className="text-body-xs-regular text-danger-primary">
          {t("pz-calendar:bad_time")}
        </p>
      )}
      <InputField
        {...field}
        label={t("pz-calendar:place")}
        maxLength={300}
        dir="auto"
        value={place}
        onChange={(e) => setPlace(e.target.value)}
      />
      <InputField
        {...field}
        label={t("pz-calendar:join")}
        type="url"
        maxLength={2000}
        dir="ltr"
        value={link}
        onChange={(e) => setLink(e.target.value)}
        error={badLink ? t("pz-calendar:link_error") : undefined}
      />
      <fieldset className="flex min-w-0 flex-col gap-2">
        <legend className="mb-2 text-body-xs-medium text-primary">{t("pz-calendar:attendees")}</legend>
        <PickPerson
          key={people.length}
          label={t("pz-calendar:add")}
          choose={(person) => setPeople([...people, person])}
          exclude={people}
          disabled={busy || people.length >= 50}
        />
        {people.map((p) => (
          <div key={p.id} className="flex items-center justify-between gap-3">
            <bdi>{p.name}</bdi>
            <Button
              variant="ghost"
              size="md"
              stretch="auto"
              label={t("common.remove")}
              aria-label={t("pz-calendar:remove_person", { name: p.name })}
              disabled={busy}
              onClick={() => setPeople(people.filter((person) => person.id !== p.id))}
            />
          </div>
        ))}
        <p className="text-body-xs-regular text-tertiary">{t("pz-calendar:visibility")}</p>
      </fieldset>
    </CalendarDialog>
  );
}

type MomentProps = {
  label: string;
  value: string;
  onChange: (value: string) => void;
  disabled: boolean;
  error?: string;
};

/** A day and a time on it. `value` is `2026-01-31T09:30`. */
function MomentField({ label, value, onChange, disabled, error }: MomentProps) {
  const [day = "", time = ""] = value.split("T");
  return (
    <DayField
      required
      label={label}
      value={day}
      onChange={(next) => onChange(`${next}T${time}`)}
      disabled={disabled}
      error={error}
    >
      <TimeSelect
        value={time.slice(0, 5)}
        onChange={(next) => onChange(`${day}T${next}`)}
        variant="select-lg"
        className="w-28 shrink-0"
        disabled={disabled}
      />
    </DayField>
  );
}
