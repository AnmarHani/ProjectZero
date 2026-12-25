// Copyright (c) 2023-present Plane Software, Inc. and contributors
// SPDX-License-Identifier: AGPL-3.0-only
// See the LICENSE file for details.

import { useEffect, useRef, useState } from "react";
import Link from "next/link";
import useSWR from "swr";
import { v4 as uuid } from "uuid";
import { Button } from "@makeplane/propel/components/button";
import { InputField } from "@makeplane/propel/components/input-field";
import { useTranslation } from "@plane/i18n";
import { useUser } from "@/hooks/store/user";
import type { TPzError } from "@/projectzero/services/pz-api.service";
import { SearchSelect } from "@/projectzero/components/search-select";
import { meetingNotesService } from "./notes.service";
import type { FollowUpDraft, NotesDraft, SavedNotes } from "./notes.service";

const fields = ["description", "agenda", "outcomes"] as const;
const inputClass =
  "w-full min-w-0 rounded-md border border-strong bg-surface-1 px-3 py-2 text-body-sm-regular text-primary";

type Props = { workspaceSlug: string } & (
  | { meetingId: string; itemId?: never }
  | { itemId: string; meetingId?: never }
);

export function MeetingNotes({ meetingId, itemId, workspaceSlug }: Props) {
  const { data: user } = useUser();
  const { t } = useTranslation();
  const key = user?.id ? ["pz-meeting-notes", user.id, workspaceSlug, meetingId, itemId] : null;
  const { data, error, mutate } = useSWR<SavedNotes, TPzError>(
    key,
    () => (itemId ? meetingNotesService.readFromItem(itemId) : meetingNotesService.read(meetingId!)),
    { keepPreviousData: false, shouldRetryOnError: false }
  );
  if (error) {
    if (["not_found", "forbidden"].includes(error.code)) return null;
    return (
      <div className="flex flex-wrap items-center gap-2" role="alert">
        <span>{t("pz-meetings:notes.load_error")}</span>
        <Button
          stretch="auto"
          type="button"
          variant="secondary"
          size="sm"
          label={t("common.retry")}
          onClick={() => void mutate()}
        />
      </div>
    );
  }
  if (!data) return null;

  return (
    <NotesContent
      key={`${user?.id}:${data.meeting_id}:${data.can_edit}`}
      notes={data}
      workspaceSlug={workspaceSlug}
      update={(next) => mutate(next, { revalidate: false })}
      refresh={() => mutate()}
    />
  );
}

function NotesContent({
  notes,
  workspaceSlug,
  update,
  refresh,
}: {
  notes: SavedNotes;
  workspaceSlug: string;
  update: (notes: SavedNotes) => Promise<unknown>;
  refresh: () => Promise<unknown>;
}) {
  const { t } = useTranslation();
  const [draft, setDraft] = useState<NotesDraft>();
  const [conversion, setConversion] = useState<(FollowUpDraft & { actionId: string }) | null>(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const edit = () => {
    setError("");
    const { revision, description, agenda, outcomes, actions } = notes;
    setDraft({ revision, description, agenda, outcomes, actions: actions.map(({ id, text }) => ({ id, text })) });
  };
  const write = async (operation: () => Promise<SavedNotes>, done: () => void) => {
    if (busy) return;
    setBusy(true);
    setError("");
    try {
      await update(await operation());
      done();
    } catch (problem) {
      const { code, message } = problem as TPzError;
      setError(code === "conflict" ? t("pz-meetings:notes.changed") : message || t("pz-common:try_again"));
      if (["forbidden", "not_found", "conflict"].includes(code)) void refresh();
    } finally {
      setBusy(false);
    }
  };
  if (!notes.can_edit && !fields.some((field) => notes[field]) && !notes.actions.length) return null;

  return (
    <section
      data-meeting-notes
      className="flex min-w-0 flex-col gap-3 border-t border-subtle pt-4 text-body-sm-regular"
    >
      <div className="flex flex-wrap items-center justify-between gap-2">
        <h3 className="text-body-sm-medium text-primary">{t("pz-meetings:notes.title")}</h3>
        {notes.can_edit && !draft && !conversion && (
          <Button
            stretch="auto"
            data-edit-meeting-notes
            type="button"
            variant="secondary"
            size="sm"
            label={t("pz-meetings:notes.edit")}
            onClick={edit}
          />
        )}
      </div>
      {draft ? (
        <>
          {fields.map((field) => (
            <label key={field} className="flex flex-col gap-1">
              {t(`pz-meetings:notes.${field}`)}
              <textarea
                data-meeting-note-field={field}
                className={inputClass}
                dir="auto"
                rows={3}
                maxLength={10000}
                disabled={busy}
                value={draft[field]}
                onChange={(event) => setDraft({ ...draft, [field]: event.currentTarget.value })}
              />
            </label>
          ))}
          <h4 className="text-body-sm-medium text-primary">{t("pz-meetings:notes.actions")}</h4>
          {draft.actions.map(({ id, text }, index) => (
            <div key={id} className="flex flex-wrap items-end gap-2">
              <div className="min-w-0 flex-1">
                <InputField
                  size="lg"
                  orientation="vertical"
                  data-meeting-action-text
                  label={t("pz-meetings:notes.action", { number: index + 1 })}
                  dir="auto"
                  maxLength={255}
                  disabled={busy}
                  value={text}
                  onChange={(event) => {
                    const value = event.currentTarget.value;
                    setDraft({
                      ...draft,
                      actions: draft.actions.map((action) => (action.id === id ? { id, text: value } : action)),
                    });
                  }}
                />
              </div>
              <Button
                stretch="auto"
                type="button"
                variant="secondary"
                size="sm"
                label={t("common.remove")}
                aria-label={t("pz-meetings:notes.remove_action", { number: index + 1 })}
                disabled={busy}
                onClick={() => setDraft({ ...draft, actions: draft.actions.filter((action) => action.id !== id) })}
              />
            </div>
          ))}
          {draft.actions.length < 50 && (
            <div>
              <Button
                stretch="auto"
                data-add-meeting-action
                type="button"
                variant="secondary"
                size="sm"
                label={t("pz-meetings:notes.add_action")}
                disabled={busy}
                onClick={() => setDraft({ ...draft, actions: [...draft.actions, { id: uuid(), text: "" }] })}
              />
            </div>
          )}
          <div className="flex flex-wrap gap-2">
            <Button
              stretch="auto"
              data-save-meeting-notes
              type="button"
              variant="primary"
              size="sm"
              label={t("pz-meetings:notes.save")}
              loading={busy}
              disabled={draft.actions.some(({ text }) => !text.trim())}
              onClick={() =>
                void write(
                  () => meetingNotesService.save(notes.meeting_id, draft),
                  () => setDraft(undefined)
                )
              }
            />
            <Button
              stretch="auto"
              type="button"
              variant="secondary"
              size="sm"
              label={t("common.cancel")}
              disabled={busy}
              onClick={() => {
                setError("");
                setDraft(undefined);
              }}
            />
          </div>
        </>
      ) : (
        <>
          {fields
            .filter((field) => notes[field])
            .map((field) => (
              <div key={field} className="space-y-1">
                <h4 className="text-body-sm-medium text-primary">{t(`pz-meetings:notes.${field}`)}</h4>
                <p dir="auto" className="wrap-anywhere whitespace-pre-wrap">
                  {notes[field]}
                </p>
              </div>
            ))}
          {notes.actions.length > 0 && (
            <>
              <h4 className="text-body-sm-medium text-primary">{t("pz-meetings:notes.actions")}</h4>
              <ol className="flex list-decimal flex-col gap-3 ps-5">
                {notes.actions.map(({ id, text, task, converted }) => (
                  <li key={id} className="min-w-0">
                    <div className="flex min-w-0 flex-wrap items-start gap-2">
                      <bdi dir="auto" className="min-w-0 flex-1 wrap-anywhere">
                        {text}
                      </bdi>
                      {task ? (
                        <Link className="text-link-primary underline" href={`/${workspaceSlug}/browse/${task.ref}/`}>
                          <bdi>{task.ref}</bdi>
                        </Link>
                      ) : converted ? (
                        <span className="text-tertiary">{t("pz-meetings:notes.task_created")}</span>
                      ) : notes.can_edit && notes.destinations.length > 0 && !conversion ? (
                        <Button
                          stretch="auto"
                          data-convert-meeting-action
                          type="button"
                          variant="secondary"
                          size="sm"
                          label={t("pz-meetings:notes.convert")}
                          onClick={() => {
                            setError("");
                            setConversion({ actionId: id, title: text, project_id: "", description: "" });
                          }}
                        />
                      ) : null}
                    </div>
                  </li>
                ))}
              </ol>
            </>
          )}
          {conversion && (
            <FollowUpForm
              task={conversion}
              destinations={notes.destinations}
              busy={busy}
              change={setConversion}
              cancel={() => {
                setError("");
                setConversion(null);
              }}
              create={() => {
                const { actionId, ...task } = conversion;
                void write(
                  () => meetingNotesService.convert(notes.meeting_id, actionId, task),
                  () => setConversion(null)
                );
              }}
            />
          )}
        </>
      )}
      {error && (
        <p role="alert" className="text-danger-primary">
          {error}
        </p>
      )}
    </section>
  );
}

type Conversion = FollowUpDraft & { actionId: string };

function FollowUpForm({
  task,
  destinations,
  busy,
  change,
  create,
  cancel,
}: {
  task: Conversion;
  destinations: SavedNotes["destinations"];
  busy: boolean;
  change: (task: Conversion) => void;
  create: () => void;
  cancel: () => void;
}) {
  const { t } = useTranslation();
  const form = useRef<HTMLFieldSetElement>(null);
  useEffect(() => {
    form.current?.querySelector("button")?.focus({ preventScroll: true });
    form.current?.scrollIntoView({ block: "nearest" });
  }, []);
  return (
    <fieldset ref={form} className="flex min-w-0 flex-col gap-3 rounded-md border border-subtle p-3" disabled={busy}>
      <legend className="px-1 text-body-sm-medium text-primary">{t("pz-meetings:notes.follow_up")}</legend>
      <SearchSelect
        label={t("pz-meetings:notes.destination")}
        placeholder={t("pz-meetings:notes.select_destination")}
        value={task.project_id}
        onChange={(project_id) => change({ ...task, project_id })}
        options={destinations.map(({ id, name }) => ({ value: id, label: name }))}
      />
      <InputField
        size="lg"
        orientation="vertical"
        data-meeting-task-title
        label={t("pz-meetings:notes.task_title")}
        dir="auto"
        maxLength={255}
        value={task.title}
        onChange={(event) => change({ ...task, title: event.currentTarget.value })}
      />
      <label className="flex flex-col gap-1">
        {t("pz-meetings:notes.task_description")}
        <textarea
          data-meeting-task-description
          className={inputClass}
          dir="auto"
          rows={3}
          maxLength={10000}
          value={task.description}
          onChange={(event) => change({ ...task, description: event.currentTarget.value })}
        />
      </label>
      <div className="flex flex-wrap gap-2">
        <Button
          stretch="auto"
          data-create-meeting-task
          type="button"
          variant="primary"
          size="sm"
          label={t("pz-meetings:notes.create")}
          disabled={!task.title.trim() || !destinations.some(({ id }) => id === task.project_id)}
          loading={busy}
          onClick={create}
        />
        <Button
          stretch="auto"
          type="button"
          variant="secondary"
          size="sm"
          label={t("common.cancel")}
          onClick={cancel}
        />
      </div>
    </fieldset>
  );
}
