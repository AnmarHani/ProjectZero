// SPDX-License-Identifier: AGPL-3.0-only

import { useState } from "react";
import { observer } from "mobx-react";
import Link from "next/link";
import { useParams } from "react-router";
import useSWR from "swr";
import { Badge } from "@makeplane/propel/components/badge";
import { Button } from "@makeplane/propel/components/button";
import { Icon } from "@makeplane/propel/components/icon";
import { IconButton } from "@makeplane/propel/components/icon-button";
import { InputField } from "@makeplane/propel/components/input-field";
import { Menu, MenuContent, MenuItem, MenuTrigger } from "@makeplane/propel/components/menu";
import { SelectField } from "@makeplane/propel/components/select-field";
import { Tab, Tabs, TabsList } from "@makeplane/propel/components/tabs";
import {
  CopyOutline,
  DeleteOutline,
  MoreHorizontalOutline,
  RepeatOutline,
  SearchOutline,
} from "@makeplane/propel/icons";
import { ConfirmDialog } from "@plane/blocks/dialog";
import { EmptyStateCompact } from "@plane/blocks/empty-state";
import { setToast } from "@plane/blocks/toast";
import { useTranslation } from "@plane/i18n";
import { renderFormattedDate } from "@plane/utils";
import { DataTable } from "@/components/common/data-table";
import type { DataTableColumn } from "@/components/common/data-table";
import { FiltersDropdown } from "@/components/issues/issue-layouts/filters";
import { useUser } from "@/hooks/store/user";
import useLocalStorage from "@/hooks/use-local-storage";
import { DisplayChoice } from "@/projectzero/components/display-choice";
import { isolated } from "@/projectzero/i18n/label";
import { workingDaysService } from "@/projectzero/services/working-days.service";
import { useAccess } from "@/projectzero/store/use-access";
import { defaults, groups, orders, recipientLabel, sections } from "./library";
import type { TDisplay } from "./library";
import { ContentsCount, OrphanRow, TemplatePeek } from "./library-details";
import type { TPzError } from "@/projectzero/services/pz-api.service";
import { templateService } from "@/projectzero/services/template.service";
import type { TTemplate, TTemplateKind, TTemplateOrigin } from "@/projectzero/services/template.service";
import { NewTemplateDialog } from "./new-template-dialog";
import { RepeatDialog } from "./repeat/repeat-dialog";
import { ShareTemplateDialog } from "./share-dialog";
import { sharingChip } from "./sharing-chip";
import { RepeatingWorkLink, useOwnScheduleHint } from "./repeat/repeating-work";
import { useWideScreen } from "./many/launch";
import { UseTemplateDialog } from "./use-dialog";

const ORIGINS: TTemplateOrigin[] = ["", "mine", "shared", "examples"];
const KINDS: TTemplateKind[] = ["work_item", "cycle", "project"];

/** The templates one may use, in tabs by where they come from. */
export const TemplatesList = observer(function TemplatesList() {
  const { data: user } = useUser();
  const { can } = useAccess();
  return user ? <Library key={user.id} viewer={user.id} manage={can("org.settings.manage")} /> : null;
});
function Library({ viewer, manage }: { viewer: string; manage: boolean }) {
  const { t, currentLocale } = useTranslation();
  const { workspaceSlug = "" } = useParams();
  const wideScreen = useWideScreen();
  const pageOf = (template: TTemplate) => `/${String(workspaceSlug)}/templates/${template.id}`;
  const [isNew, setIsNew] = useState(false);
  const { storedValue, setValue } = useLocalStorage<TDisplay>("pz-templates-display:" + viewer, defaults);
  const display = { ...defaults, ...storedValue };
  const tabs: TDisplay["origin"][] = manage ? [...ORIGINS, "orphans"] : ORIGINS;
  const origin = tabs.includes(display.origin) ? display.origin : "";
  const kind = display.kind && KINDS.includes(display.kind) ? display.kind : "";
  const group = groups.includes(display.group) ? display.group : "none";
  const order = orders.includes(display.order) ? display.order : "recent";
  const [peek, setPeek] = useState<TTemplate | null>(null);
  const { data: days } = useSWR(manage ? "pz-working-days" : null, workingDaysService.load);
  const {
    data: lost,
    error: lostError,
    mutate: refreshLost,
  } = useSWR(origin === "orphans" ? ["pz-template-orphans", viewer, currentLocale] : null, templateService.orphans);
  const [words, setWords] = useState("");
  const [pages, setPages] = useState<(string | null)[]>([null]);
  const [deleting, setDeleting] = useState<Pick<TTemplate, "id" | "name"> | null>(null);
  const [using, setUsing] = useState<TTemplate | null>(null);
  const [repeating, setRepeating] = useState<TTemplate | null>(null);
  const [sharing, setSharing] = useState<TTemplate | null>(null);
  // Set once the server says that schedules use the template; the second question pauses them.
  const [schedules, setSchedules] = useState(0);
  const [busy, setBusy] = useState(false);
  const q = words.trim();
  const { data, error, mutate } = useSWR(
    origin === "orphans" ? null : ["pz-templates", viewer, currentLocale, origin, kind, order, q, pages],
    async () => {
      const found = await Promise.all(
        pages.map((cursor) =>
          templateService.list({ origin: origin === "orphans" ? "" : origin, kind, order, q, cursor })
        )
      );
      return { results: found.flatMap(({ results }) => results), next: found[found.length - 1]?.next_cursor ?? null };
    }
  );
  const scheduleHint = useOwnScheduleHint(viewer, !!data?.results.length);
  const filter = (change: () => void) => {
    change();
    setPages([null]);
  };

  const changeDisplay = (next: Partial<TDisplay>) => filter(() => setValue({ ...display, ...next }));
  const failed = (title: string, refusal: unknown) => {
    const { message } = refusal as TPzError;
    setToast({ type: "error", title, message: message || t("pz-common:try_again") });
  };

  const duplicate = async (template: TTemplate) => {
    try {
      await templateService.duplicate(template.id);
      setToast({ type: "success", title: t("pz-templates:duplicated", { name: template.name.label }) });
      await mutate();
    } catch (refusal) {
      failed(t("pz-templates:not_duplicated"), refusal);
    }
  };

  const hide = async (template: TTemplate) => {
    try {
      await templateService.setHidden(template.id, !template.hidden);
      await mutate();
    } catch (refusal) {
      failed(t("pz-templates:not_changed"), refusal);
    }
  };

  const remove = async () => {
    if (!deleting) return;
    setBusy(true);
    try {
      await templateService.remove(deleting.id, schedules > 0);
      setDeleting(null);
      setSchedules(0);
      if (origin === "orphans") await refreshLost();
      else await mutate();
    } catch (refusal) {
      const { code, details } = refusal as TPzError;
      if (code === "used_by_schedule") setSchedules(Number(details.count) || 1);
      else {
        setDeleting(null);
        failed(t("pz-templates:not_deleted"), refusal);
      }
    } finally {
      setBusy(false);
    }
  };

  const versionText = ({ version, has_draft, can }: TTemplate) => {
    if (!version) return t("pz-templates:version.none");
    const text = t("pz-templates:version.number", { number: version.number });
    return has_draft && can.change ? `${text} · ${t("pz-templates:version.draft")}` : text;
  };

  const sharingText = (template: TTemplate) => {
    const shown = recipientLabel(template.sharing);
    if (shown)
      return shown.others
        ? t("pz-templates:library.and_more", { name: isolated(shown.name), count: shown.others })
        : isolated(shown.name);
    const { key, count } = sharingChip(template.sharing);
    return t(`pz-templates:sharing.${key}`, { count });
  };

  const columns: DataTableColumn<TTemplate>[] = [
    {
      key: "name",
      content: t("pz-templates:column.name"),
      tdRender: (template) => (
        <div className="flex min-w-48 flex-col gap-0.5 py-2 whitespace-normal">
          <button
            type="button"
            className="cursor-pointer self-start text-start text-body-sm-medium text-primary hover:underline"
            onClick={() => setPeek(template)}
          >
            <bdi>{template.name.label}</bdi>
          </button>
          {template.description.label && (
            <span className="line-clamp-2 text-body-xs-regular text-secondary" dir="auto">
              {template.description.label}
            </span>
          )}
          <ContentsCount counts={template.counts} />
          <span className="text-body-xs-regular text-secondary empty:hidden">{scheduleHint(template.id)}</span>
        </div>
      ),
    },
    {
      key: "kind",
      content: t("pz-templates:column.kind"),
      tdRender: (template) => <span className="text-secondary">{t(`pz-templates:kind.${template.kind}`)}</span>,
    },
    {
      key: "version",
      content: t("pz-templates:column.version"),
      tdRender: (template) => <span className="text-secondary">{versionText(template)}</span>,
    },
    {
      key: "sharing",
      content: t("pz-templates:column.sharing"),
      tdRender: (template) => (
        <div className="flex items-center gap-1">
          {template.example ? (
            <Badge variant="neutral" size="sm" label={t("pz-templates:example")} />
          ) : (
            <span className="text-secondary">{sharingText(template)}</span>
          )}
          {template.hidden && <Badge variant="warning" size="sm" label={t("pz-templates:hidden")} />}
        </div>
      ),
    },
    {
      key: "owner",
      content: t("pz-templates:column.owner"),
      tdRender: ({ owner, mine, example }) => (
        <span className="text-secondary">
          {mine ? t("pz-templates:you") : example ? "" : (owner?.display_name ?? t("pz-templates:left"))}
        </span>
      ),
    },
    {
      key: "used",
      content: t("pz-templates:column.used"),
      tdRender: ({ uses, last_used_at }) => (
        <span className="text-secondary">
          {uses
            ? last_used_at
              ? t("pz-templates:used_last", { count: uses, last: renderFormattedDate(last_used_at) ?? "" })
              : t("pz-templates:used", { count: uses })
            : t("pz-templates:not_used")}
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
              label={t("pz-templates:use.action")}
              aria-label={`${t("pz-templates:use.action")} ${template.name.label}`}
              onClick={() => setUsing(template)}
            />
          )}
          <Menu>
            <MenuTrigger
              render={
                <IconButton
                  variant="ghost"
                  size="sm"
                  aria-label={t("pz-templates:more", { name: template.name.label })}
                  icon={<Icon icon={MoreHorizontalOutline} />}
                />
              }
            />
            <MenuContent side="bottom" align="end">
              <MenuItem label={t("pz-templates:open")} render={<Link href={pageOf(template)} />} />
              {wideScreen && template.can.use && template.version && !template.hidden && (
                <MenuItem label={t("pz-templates:many.action")} render={<Link href={pageOf(template) + "/many"} />} />
              )}
              {template.can.use && template.version && !template.hidden && template.kind !== "project" && (
                <MenuItem
                  icon={<Icon icon={RepeatOutline} />}
                  label={t("pz-templates:repeat.menu")}
                  onClick={() => setRepeating(template)}
                />
              )}
              {template.version && (
                <MenuItem
                  icon={<Icon icon={CopyOutline} />}
                  label={t("pz-templates:duplicate")}
                  onClick={() => void duplicate(template)}
                />
              )}
              {template.can.share && !template.example && (
                <MenuItem label={t("pz-templates:share.action")} onClick={() => setSharing(template)} />
              )}
              {template.can.hide && (
                <MenuItem
                  label={t(template.hidden ? "pz-templates:show" : "pz-templates:hide")}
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
    if (origin === "orphans") {
      if (lostError)
        return (
          <EmptyStateCompact
            assetKey="unknown"
            title={t("pz-templates:could_not_load")}
            actions={[{ label: t("common.retry"), onClick: () => void refreshLost(), variant: "secondary" }]}
          />
        );
      if (!lost) return <p role="status">{t("pz-templates:editor.loading")}</p>;
      const matches = lost.results.filter((row) =>
        [row.name.en, row.name.ar].some((name) => name?.toLowerCase().includes(q.toLowerCase()))
      );
      return matches.length ? (
        <ul>
          {matches.map((row) => (
            <OrphanRow key={row.id} row={row} refresh={refreshLost} remove={() => setDeleting(row)} />
          ))}
        </ul>
      ) : (
        <EmptyStateCompact
          assetKey="template"
          title={t(q ? "pz-templates:none_found" : "pz-templates:library.none_lost")}
        />
      );
    }
    if (!data && error)
      return (
        <EmptyStateCompact
          assetKey="unknown"
          title={t("pz-templates:could_not_load")}
          rootClassName="rounded-lg border border-subtle py-10"
          actions={[{ label: t("common.retry"), onClick: () => void mutate(), variant: "secondary" }]}
        />
      );
    if (data?.results.length === 0)
      return (
        <EmptyStateCompact
          assetKey="template"
          title={t(q || kind ? "pz-templates:none_found" : `pz-templates:none.${origin || "all"}`)}
          rootClassName="rounded-lg border border-subtle py-10"
        />
      );
    return (
      <>
        {!data || group === "none" ? (
          <DataTable columns={columns} data={data?.results ?? []} keyExtractor={({ id }) => id} isLoading={!data} />
        ) : (
          sections(data.results, group, t, currentLocale).map((section) => (
            <details key={group + section.key} open className="min-w-0">
              <summary className="cursor-pointer rounded-md bg-surface-2 px-3 py-2 text-body-sm-medium">
                <bdi>{section.label}</bdi> <span className="text-secondary">{section.rows.length}</span>
              </summary>
              <DataTable columns={columns} data={section.rows} keyExtractor={({ id }) => id} />
            </details>
          ))
        )}
        {data?.next && (
          <div className="flex justify-center">
            <Button
              variant="secondary"
              stretch="auto"
              size="sm"
              label={t("pz-templates:more_templates")}
              onClick={() => setPages((now) => [...now, data.next])}
            />
          </div>
        )}
      </>
    );
  };

  return (
    <section className="flex flex-col gap-4">
      {days?.confirmed === false && manage && (
        <Link
          href={`/${String(workspaceSlug)}/settings/`}
          className="text-body-sm-medium text-link-primary hover:underline"
        >
          {t("pz-templates:library.working_days")}
        </Link>
      )}
      <div className="flex max-w-full flex-wrap items-center justify-between gap-x-4 gap-y-2">
        <div className="min-w-0 overflow-x-auto">
          <Tabs
            variant="underline"
            value={origin}
            onValueChange={(value) => changeDisplay({ origin: value as TDisplay["origin"] })}
          >
            <TabsList aria-label={t("pz-templates:title")}>
              {tabs.map((key) => (
                <Tab key={key || "all"} value={key} label={t(`pz-templates:origin.${key || "all"}`)} />
              ))}
            </TabsList>
          </Tabs>
        </div>
        <RepeatingWorkLink />
      </div>
      <div className="flex flex-wrap items-end justify-end gap-3">
        <div className="min-w-56 flex-1">
          <InputField
            size="md"
            type="search"
            orientation="vertical"
            dir="auto"
            value={words}
            placeholder={t("pz-templates:search")}
            aria-label={t("pz-templates:search")}
            startIcon={<Icon icon={SearchOutline} tint="tertiary" />}
            onChange={(event) => filter(() => setWords(event.target.value))}
          />
        </div>
        {origin !== "orphans" && (
          <>
            <div className="*:w-full max-md:flex-1 md:w-40 [&_*]:min-w-0 [&_button]:w-full">
              <SelectField
                size="md"
                width="fit"
                aria-label={t("pz-templates:column.kind")}
                value={kind}
                onValueChange={(value) => changeDisplay({ kind: (value ?? "") as TTemplateKind | "" })}
                options={[
                  { value: "", label: t("pz-templates:kind.all") },
                  ...KINDS.map((one) => ({ value: one, label: t(`pz-templates:kind.${one}`) })),
                ]}
              />
            </div>
            <FiltersDropdown title={t("common.display")} placement="bottom-end">
              <DisplayChoice
                label={t("common.group_by")}
                value={group}
                options={groups}
                labels={{
                  none: "common.none",
                  kind: "pz-templates:column.kind",
                  owner: "pz-templates:column.owner",
                  source: "pz-templates:library.source",
                }}
                onChange={(value) => changeDisplay({ group: value })}
              />
              <DisplayChoice
                label={t("common.order_by.label")}
                value={order}
                options={orders}
                labels={{
                  recent: "pz-templates:library.recent",
                  name: "pz-templates:column.name",
                  uses: "pz-templates:library.uses",
                }}
                onChange={(value) => changeDisplay({ order: value })}
              />
            </FiltersDropdown>
          </>
        )}
        <Button
          variant="primary"
          size="md"
          stretch="auto"
          label={t("pz-templates:new.action")}
          onClick={() => setIsNew(true)}
        />
      </div>
      {body()}
      {peek && (
        <TemplatePeek
          template={peek}
          viewer={viewer}
          href={pageOf(peek)}
          onClose={() => setPeek(null)}
          onUse={() => {
            setUsing(peek);
            setPeek(null);
          }}
        />
      )}
      {isNew && <NewTemplateDialog onClose={() => setIsNew(false)} />}
      {using && <UseTemplateDialog template={using} onClose={() => setUsing(null)} onUsed={() => void mutate()} />}
      {repeating && <RepeatDialog template={repeating} onClose={() => setRepeating(null)} />}
      {sharing && <ShareTemplateDialog template={sharing} onClose={() => setSharing(null)} />}
      <ConfirmDialog
        isOpen={!!deleting}
        isSubmitting={busy}
        variant="danger"
        title={t("pz-templates:delete.title")}
        content={
          schedules
            ? t("pz-templates:delete.schedules", { name: deleting?.name.label ?? "", count: schedules })
            : t("pz-templates:delete.text", { name: deleting?.name.label ?? "" })
        }
        primaryButtonText={{
          default: t(schedules ? "pz-templates:delete.pause_and_delete" : "common.actions.delete"),
          loading: t(schedules ? "pz-templates:delete.pause_and_delete" : "common.actions.delete"),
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
