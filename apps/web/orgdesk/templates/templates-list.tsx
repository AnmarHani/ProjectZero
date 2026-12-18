// SPDX-License-Identifier: AGPL-3.0-only

import { useState } from "react";
import Link from "next/link";
import { useParams } from "react-router";
import useSWR from "swr";
import { Badge } from "@makeplane/propel/components/badge";
import { Button } from "@makeplane/propel/components/button";
import { Icon } from "@makeplane/propel/components/icon";
import { IconButton } from "@makeplane/propel/components/icon-button";
import { Input } from "@makeplane/propel/components/input";
import { Menu, MenuContent, MenuItem, MenuTrigger } from "@makeplane/propel/components/menu";
import { SelectField } from "@makeplane/propel/components/select-field";
import { Tab, Tabs, TabsList } from "@makeplane/propel/components/tabs";
import { CopyOutline, DeleteOutline, MoreHorizontalOutline, RepeatOutline } from "@makeplane/propel/icons";
import { ConfirmDialog } from "@plane/blocks/dialog";
import { EmptyStateCompact } from "@plane/blocks/empty-state";
import { setToast } from "@plane/blocks/toast";
import { useTranslation } from "@plane/i18n";
import { renderFormattedDate } from "@plane/utils";
import { DataTable } from "@/components/common/data-table";
import type { DataTableColumn } from "@/components/common/data-table";
import type { TOdError } from "@/orgdesk/services/od-api.service";
import { templateService } from "@/orgdesk/services/template.service";
import type { TTemplate, TTemplateKind, TTemplateOrigin } from "@/orgdesk/services/template.service";
import { NewTemplateDialog } from "./new-template-dialog";
import { RepeatDialog } from "./repeat/repeat-dialog";
import { ShareTemplateDialog } from "./share-dialog";
import { sharingChip } from "./sharing-chip";
import { ScheduleList } from "./repeat/repeating-work";
import { UseTemplateDialog } from "./use-dialog";

const ORIGINS: TTemplateOrigin[] = ["", "mine", "shared", "examples", "repeating"];
const KINDS: TTemplateKind[] = ["work_item", "cycle", "project"];

/** The templates one may use, in tabs by where they come from (FR-24.5). */
export function TemplatesList() {
  const { t } = useTranslation();
  const { workspaceSlug = "" } = useParams();
  const pageOf = (template: TTemplate) => `/${String(workspaceSlug)}/templates/${template.id}`;
  const [isNew, setIsNew] = useState(false);
  const [origin, setOrigin] = useState<TTemplateOrigin>("");
  const [kind, setKind] = useState<TTemplateKind | "">("");
  const [words, setWords] = useState("");
  const [pages, setPages] = useState<(string | null)[]>([null]);
  const [deleting, setDeleting] = useState<TTemplate | null>(null);
  const [using, setUsing] = useState<TTemplate | null>(null);
  const [repeating, setRepeating] = useState<TTemplate | null>(null);
  const [sharing, setSharing] = useState<TTemplate | null>(null);
  // Set once the server says that schedules use the template; the second question pauses them.
  const [schedules, setSchedules] = useState(0);
  const [busy, setBusy] = useState(false);
  const q = words.trim();
  const { data, error, mutate } = useSWR(
    origin === "repeating" ? null : ["od-templates", origin, kind, q, pages],
    async () => {
      const found = await Promise.all(pages.map((cursor) => templateService.list({ origin, kind, q, cursor })));
      return { results: found.flatMap(({ results }) => results), next: found[found.length - 1]?.next_cursor ?? null };
    }
  );
  const filter = (change: () => void) => {
    change();
    setPages([null]);
  };

  const failed = (title: string, refusal: unknown) => {
    const { message } = refusal as TOdError;
    setToast({ type: "error", title, message: message || t("od-common:try_again") });
  };

  const duplicate = async (template: TTemplate) => {
    try {
      await templateService.duplicate(template.id);
      setToast({ type: "success", title: t("od-templates:duplicated", { name: template.name.label }) });
      await mutate();
    } catch (refusal) {
      failed(t("od-templates:not_duplicated"), refusal);
    }
  };

  const hide = async (template: TTemplate) => {
    try {
      await templateService.setHidden(template.id, !template.hidden);
      await mutate();
    } catch (refusal) {
      failed(t("od-templates:not_changed"), refusal);
    }
  };

  const remove = async () => {
    if (!deleting) return;
    setBusy(true);
    try {
      await templateService.remove(deleting.id, schedules > 0);
      setDeleting(null);
      setSchedules(0);
      await mutate();
    } catch (refusal) {
      const { code, details } = refusal as TOdError;
      if (code === "used_by_schedule") setSchedules(Number(details.count) || 1);
      else {
        setDeleting(null);
        failed(t("od-templates:not_deleted"), refusal);
      }
    } finally {
      setBusy(false);
    }
  };

  const versionText = ({ version, has_draft, can }: TTemplate) => {
    if (!version) return t("od-templates:version.none");
    const text = t("od-templates:version.number", { number: version.number });
    return has_draft && can.change ? `${text} · ${t("od-templates:version.draft")}` : text;
  };

  const sharingText = (template: TTemplate) => {
    const { key, count } = sharingChip(template.sharing);
    return t(`od-templates:sharing.${key}`, { count });
  };

  const columns: DataTableColumn<TTemplate>[] = [
    {
      key: "name",
      content: t("od-templates:column.name"),
      tdRender: (template) => (
        <div className="flex min-w-48 flex-col gap-0.5 py-2 whitespace-normal">
          <Link href={pageOf(template)} className="text-body-sm-medium text-primary hover:underline" dir="auto">
            {template.name.label}
          </Link>
          {template.description.label && (
            <span className="line-clamp-2 text-body-xs-regular text-secondary" dir="auto">
              {template.description.label}
            </span>
          )}
        </div>
      ),
    },
    {
      key: "kind",
      content: t("od-templates:column.kind"),
      tdRender: (template) => <span className="text-secondary">{t(`od-templates:kind.${template.kind}`)}</span>,
    },
    {
      key: "version",
      content: t("od-templates:column.version"),
      tdRender: (template) => <span className="text-secondary">{versionText(template)}</span>,
    },
    {
      key: "sharing",
      content: t("od-templates:column.sharing"),
      tdRender: (template) => (
        <div className="flex items-center gap-1">
          {template.example ? (
            <Badge variant="neutral" size="sm" label={t("od-templates:example")} />
          ) : (
            <span className="text-secondary">{sharingText(template)}</span>
          )}
          {template.hidden && <Badge variant="warning" size="sm" label={t("od-templates:hidden")} />}
        </div>
      ),
    },
    {
      key: "owner",
      content: t("od-templates:column.owner"),
      tdRender: ({ owner, mine, example }) => (
        <span className="text-secondary">
          {mine ? t("od-templates:you") : example ? "" : (owner?.display_name ?? t("od-templates:left"))}
        </span>
      ),
    },
    {
      key: "used",
      content: t("od-templates:column.used"),
      tdRender: ({ uses, last_used_at }) => (
        <span className="text-secondary">
          {uses
            ? last_used_at
              ? t("od-templates:used_last", { count: uses, last: renderFormattedDate(last_used_at) ?? "" })
              : t("od-templates:used", { count: uses })
            : t("od-templates:not_used")}
        </span>
      ),
    },
    {
      key: "actions",
      content: "",
      padding: "trigger",
      tdRender: (template) => (
        <div className="flex items-center justify-end gap-1 px-2 py-1">
          {template.can.use && template.version && (
            <Button
              variant="secondary"
              size="sm"
              stretch="auto"
              label={t("od-templates:use.action")}
              aria-label={`${t("od-templates:use.action")} ${template.name.label}`}
              onClick={() => setUsing(template)}
            />
          )}
          <Menu>
            <MenuTrigger
              render={
                <IconButton
                  variant="ghost"
                  size="sm"
                  aria-label={t("od-templates:more", { name: template.name.label })}
                  icon={<Icon icon={MoreHorizontalOutline} />}
                />
              }
            />
            <MenuContent side="bottom" align="end">
              <MenuItem label={t("od-templates:open")} render={<Link href={pageOf(template)} />} />
              {template.can.use && template.version && !template.hidden && template.kind !== "project" && (
                <MenuItem
                  icon={<Icon icon={RepeatOutline} />}
                  label={t("od-templates:repeat.menu")}
                  onClick={() => setRepeating(template)}
                />
              )}
              {template.version && (
                <MenuItem
                  icon={<Icon icon={CopyOutline} />}
                  label={t("od-templates:duplicate")}
                  onClick={() => void duplicate(template)}
                />
              )}
              {template.can.share && !template.example && (
                <MenuItem label={t("od-templates:share.action")} onClick={() => setSharing(template)} />
              )}
              {template.can.hide && (
                <MenuItem
                  label={t(template.hidden ? "od-templates:show" : "od-templates:hide")}
                  onClick={() => void hide(template)}
                />
              )}
              {template.can.delete && (
                <MenuItem
                  variant="danger"
                  icon={<Icon icon={DeleteOutline} />}
                  label={t("common.actions.delete")}
                  onClick={() => setDeleting(template)}
                />
              )}
            </MenuContent>
          </Menu>
        </div>
      ),
    },
  ];

  const body = () => {
    // Under "Repeating", the person's schedules, each with its next day (design 11.14, "Repeating").
    if (origin === "repeating") return <ScheduleList emptyText={t("od-templates:repeat.none_mine")} />;
    if (!data && error)
      return (
        <EmptyStateCompact
          assetKey="unknown"
          title={t("od-templates:could_not_load")}
          rootClassName="rounded-lg border border-subtle py-10"
          actions={[{ label: t("common.retry"), onClick: () => void mutate(), variant: "secondary" }]}
        />
      );
    if (data?.results.length === 0)
      return (
        <EmptyStateCompact
          assetKey="template"
          title={t(q || kind ? "od-templates:none_found" : `od-templates:none.${origin || "all"}`)}
          rootClassName="rounded-lg border border-subtle py-10"
        />
      );
    return (
      <>
        <DataTable columns={columns} data={data?.results ?? []} keyExtractor={({ id }) => id} isLoading={!data} />
        {data?.next && (
          <div className="flex justify-center">
            <Button
              variant="secondary"
              stretch="auto"
              size="sm"
              label={t("od-templates:more_templates")}
              onClick={() => setPages((now) => [...now, data.next])}
            />
          </div>
        )}
      </>
    );
  };

  return (
    <section className="flex flex-col gap-4">
      <Tabs
        variant="underline"
        value={origin}
        onValueChange={(value) => filter(() => setOrigin(value as TTemplateOrigin))}
      >
        <TabsList aria-label={t("od-templates:title")}>
          {ORIGINS.map((key) => (
            <Tab key={key || "all"} value={key} label={t(`od-templates:origin.${key || "all"}`)} />
          ))}
        </TabsList>
      </Tabs>
      <div className="flex flex-wrap items-end justify-end gap-3">
        {origin !== "repeating" && (
          <>
            <div className="min-w-56 flex-1">
              <Input
                size="md"
                type="search"
                dir="auto"
                value={words}
                placeholder={t("od-templates:search")}
                aria-label={t("od-templates:search")}
                onChange={(event) => filter(() => setWords(event.target.value))}
              />
            </div>
            <div className="w-48">
              <SelectField
                size="md"
                aria-label={t("od-templates:column.kind")}
                value={kind}
                onValueChange={(value) => filter(() => setKind((value ?? "") as TTemplateKind | ""))}
                options={[
                  { value: "", label: t("od-templates:kind.all") },
                  ...KINDS.map((one) => ({ value: one, label: t(`od-templates:kind.${one}`) })),
                ]}
              />
            </div>
          </>
        )}
        <Button
          variant="primary"
          size="md"
          stretch="auto"
          label={t("od-templates:new.action")}
          onClick={() => setIsNew(true)}
        />
      </div>
      {body()}
      {isNew && <NewTemplateDialog onClose={() => setIsNew(false)} />}
      {using && <UseTemplateDialog template={using} onClose={() => setUsing(null)} onUsed={() => void mutate()} />}
      {repeating && <RepeatDialog template={repeating} onClose={() => setRepeating(null)} />}
      {sharing && <ShareTemplateDialog template={sharing} onClose={() => setSharing(null)} />}
      <ConfirmDialog
        isOpen={!!deleting}
        isSubmitting={busy}
        variant="danger"
        title={t("od-templates:delete.title")}
        content={
          schedules
            ? t("od-templates:delete.schedules", { name: deleting?.name.label ?? "", count: schedules })
            : t("od-templates:delete.text", { name: deleting?.name.label ?? "" })
        }
        primaryButtonText={{
          default: t(schedules ? "od-templates:delete.pause_and_delete" : "common.actions.delete"),
          loading: t(schedules ? "od-templates:delete.pause_and_delete" : "common.actions.delete"),
        }}
        handleClose={() => {
          setDeleting(null);
          setSchedules(0);
        }}
        handleSubmit={remove}
      />
    </section>
  );
}
