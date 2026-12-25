// SPDX-License-Identifier: AGPL-3.0-only

import { useState } from "react";
import useSWR from "swr";
import { Banner } from "@makeplane/propel/components/banner";
import { Button } from "@makeplane/propel/components/button";
import { SelectField } from "@makeplane/propel/components/select-field";
import { ConfirmDialog } from "@plane/blocks/dialog";
import { setToast } from "@plane/blocks/toast";
import { useTranslation } from "@plane/i18n";
import { DataTable } from "@/components/common/data-table";
import type { DataTableColumn } from "@/components/common/data-table";
import { SettingsHeading } from "@/components/settings/heading";
import { isolated } from "@/projectzero/i18n/label";
import { meetingSettingsService } from "@/projectzero/services/meetings-settings.service";
import type { TEventType, TEventTypes } from "@/projectzero/services/meetings-settings.service";
import { calendlyFailure } from "./problems";

type Props = {
  accountKey: string;
  /** How far ahead Calendly is read, and how often, for the link dialog. */
  windowDays: number;
  intervalMinutes: number;
};

/** A change waiting for its dialog. `project` null removes the link. */
type TAsked = { row: TEventType; project: { id: string; label: string } | null };

/** The value of "Not linked" in the select. A project's ID is never empty. */
const NOT_LINKED = "";

/** Which project the bookings of each Calendly event type go to. */
export function EventTypeLinks({ windowDays, intervalMinutes, accountKey }: Props) {
  const { t } = useTranslation();
  const { data, error, mutate, isValidating } = useSWR(
    ["pz-meeting-event-types", accountKey],
    meetingSettingsService.eventTypes,
    {
      revalidateOnFocus: false,
      revalidateOnReconnect: false,
    }
  );
  const [asked, setAsked] = useState<TAsked | null>(null);
  const [isSaving, setIsSaving] = useState(false);

  const save = async () => {
    if (!asked || !data) return;
    setIsSaving(true);
    try {
      const row = await meetingSettingsService.link(asked.row.uri, asked.project?.id ?? null);
      const results = data.results.map((one) => (one.uri === row.uri ? { ...one, ...row } : one));
      await mutate({ ...data, results } satisfies TEventTypes, { revalidate: false });
      setAsked(null);
    } catch (refusal) {
      setToast({ type: "error", title: t(calendlyFailure(refusal)) });
    } finally {
      setIsSaving(false);
    }
  };

  const choose = (row: TEventType, value: string | null) => {
    const id = value ?? NOT_LINKED;
    if (id === (row.project?.id ?? NOT_LINKED)) return;
    const project = id === NOT_LINKED ? null : (data?.projects.find((one) => one.id === id) ?? null);
    if (id !== NOT_LINKED && !project) return;
    setAsked({ row, project });
  };

  const columns: DataTableColumn<TEventType>[] = [
    {
      key: "name",
      content: t("pz-meetings:links.columns.type"),
      tdRender: (row) => (
        <div className="flex min-w-0 flex-col gap-0.5">
          <bdi dir="auto" className="truncate text-primary">
            {row.name}
          </bdi>
          {row.gone && (
            <span className="text-caption-md-regular text-danger-primary">{t("pz-meetings:links.gone")}</span>
          )}
          {!row.gone && row.active === false && (
            <span className="text-caption-md-regular text-warning-primary">{t("pz-meetings:links.switched_off")}</span>
          )}
        </div>
      ),
    },
    {
      key: "owner",
      content: t("pz-meetings:links.columns.owner"),
      tdRender: ({ owner }) => (
        <bdi dir="auto" className="truncate text-secondary">
          {owner}
        </bdi>
      ),
    },
    {
      key: "project",
      content: t("pz-meetings:links.columns.project"),
      // The select owns the cell, so the cell's truncating gutter does not clip its focus ring.
      padding: "trigger",
      tdRender: (row) => {
        const current = row.project;
        // An archived project is not offered, but the row still shows where it points.
        const offered = [
          ...(current && !data?.projects.some((one) => one.id === current.id) ? [current] : []),
          ...(data?.projects ?? []),
        ];
        return (
          <div className="flex min-w-48 flex-col gap-1 px-3 py-1.5">
            <SelectField<string>
              size="md"
              aria-label={t("pz-meetings:links.choose_for", { type: row.name })}
              options={[
                { value: NOT_LINKED, label: t("pz-meetings:links.not_linked") },
                ...offered.map(({ id, label }) => ({ value: id, label })),
              ]}
              value={current?.id ?? NOT_LINKED}
              disabled={isSaving || (row.gone && !current)}
              onValueChange={(value) => choose(row, value)}
            />
            {current?.archived && (
              <span className="text-caption-md-regular text-warning-primary">{t("pz-meetings:links.archived")}</span>
            )}
          </div>
        );
      },
    },
  ];

  const name = (text: string) => isolated(text);
  const old = asked?.row.project;
  return (
    <section className="flex flex-col gap-4">
      <SettingsHeading
        variant="h6"
        title={t("pz-meetings:links.heading")}
        description={t("pz-meetings:links.about")}
        control={
          <Button
            variant="secondary"
            size="md"
            stretch="auto"
            label={t("pz-meetings:links.read_again")}
            loading={isValidating}
            onClick={() => void mutate()}
          />
        }
      />
      {error && <Banner variant="danger" placement="inline" title={t("pz-meetings:links.could_not_load")} />}
      {data?.problem && <Banner variant="warning" placement="inline" title={t("pz-meetings:links.not_read")} />}
      {data && !data.problem && data.results.length === 0 && (
        <p className="text-body-sm-regular text-tertiary">{t("pz-meetings:links.empty")}</p>
      )}
      {(!data || data.results.length > 0) && !error && (
        <DataTable columns={columns} data={data?.results ?? []} keyExtractor={({ uri }) => uri} isLoading={!data} />
      )}
      <ConfirmDialog
        isOpen={!!asked}
        isSubmitting={isSaving}
        variant={asked?.project ? "primary" : "warning"}
        title={
          asked?.project
            ? t("pz-meetings:links.link_dialog.title", {
                type: name(asked.row.name),
                project: name(asked.project.label),
              })
            : t("pz-meetings:links.unlink_dialog.title", { type: name(asked?.row.name ?? "") })
        }
        content={
          asked?.project
            ? [
                t("pz-meetings:links.link_dialog.text", {
                  project: name(asked.project.label),
                  days: windowDays,
                  minutes: intervalMinutes,
                }),
                old && old.id !== asked.project.id
                  ? t("pz-meetings:links.link_dialog.moving", { old: name(old.label) })
                  : "",
              ]
                .filter(Boolean)
                .join(" ")
            : t("pz-meetings:links.unlink_dialog.text", { project: name(old?.label ?? "") })
        }
        primaryButtonText={
          asked?.project
            ? { default: t("pz-meetings:links.link"), loading: t("pz-meetings:links.linking") }
            : { default: t("pz-meetings:links.unlink"), loading: t("pz-meetings:links.unlinking") }
        }
        handleClose={() => setAsked(null)}
        handleSubmit={save}
      />
    </section>
  );
}
