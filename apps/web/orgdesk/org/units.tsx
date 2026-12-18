// SPDX-License-Identifier: AGPL-3.0-only

import { useState } from "react";
import Link from "next/link";
import { useParams, useRouter, useSearchParams } from "next/navigation";
import useSWR from "swr";
import { Button } from "@makeplane/propel/components/button";
import { ExpandableSearch } from "@makeplane/propel/components/expandable-search";
import { Icon } from "@makeplane/propel/components/icon";
import { IconButton } from "@makeplane/propel/components/icon-button";
import { Menu, MenuContent, MenuItem, MenuTrigger } from "@makeplane/propel/components/menu";
import { DeleteOutline, EditOutline, MoreHorizontalOutline } from "@makeplane/propel/icons";
import { ConfirmDialog } from "@plane/blocks/dialog";
import { EmptyStateCompact } from "@plane/blocks/empty-state";
import { setToast } from "@plane/blocks/toast";
import { useTranslation } from "@plane/i18n";
import { DataTable } from "@/components/common/data-table";
import type { DataTableColumn } from "@/components/common/data-table";
import { SettingsHeading } from "@/components/settings/heading";
import { useReloadTree } from "@/orgdesk/places/use-tree";
import type { TOdError } from "@/orgdesk/services/od-api.service";
import { unitService } from "@/orgdesk/services/unit.service";
import type { TUnit, TUnitKind } from "@/orgdesk/services/unit.service";
import { useAccess } from "@/orgdesk/store/use-access";
import { UnitForm } from "./unit-form";
import { UnitMembers } from "./unit-members";

const NAME_CLASS =
  "max-w-md truncate rounded-xs text-body-xs-medium text-primary outline-none hover:underline focus-visible:ring-2 focus-visible:ring-accent-strong";

const matches = ({ name, code = "" }: TUnit, query: string) =>
  [name.en, name.ar, code].some((text) => text.toLowerCase().includes(query.trim().toLowerCase()));

/** The table of all departments or all teams. A row opens its page. */
export function Units({ kind, hasTab }: { kind: TUnitKind; hasTab: boolean }) {
  const { t, currentLocale } = useTranslation();
  const { workspaceSlug } = useParams();
  const router = useRouter();
  const { can } = useAccess();
  const reloadTree = useReloadTree();
  const { data: units, error, mutate } = useSWR(["od-units", kind], () => unitService.list(kind));
  const [query, setQuery] = useState("");
  // A team's panel opens when it cannot be deleted, to show where it is used. Older links opened a department's.
  const [openId, setOpenId] = useState(useSearchParams().get("open"));
  const [form, setForm] = useState<{ unit?: TUnit } | null>(null);
  const [deleting, setDeleting] = useState<TUnit | null>(null);
  const [isDeleting, setIsDeleting] = useState(false);

  const canManage = can(kind === "departments" ? "org.departments.manage" : "org.groups.manage");
  // The list also holds the departments one belongs to. Only who runs one finds its settings page.
  const opens = ({ id }: TUnit) =>
    kind === "teams" ||
    can("org.departments.manage") ||
    can("dept.members.manage", { department: id }) ||
    can("dept.settings.manage", { department: id });
  const pageOf = (id: string) =>
    `/${workspaceSlug?.toString()}/${kind === "teams" ? "teams" : "settings/departments"}/${id}`;
  const open = units?.find(({ id }) => id === openId);
  const found = units?.filter((unit) => matches(unit, query)) ?? [];

  const remove = async () => {
    if (!deleting) return;
    setIsDeleting(true);
    try {
      await unitService.remove(kind, deleting.id);
      await mutate();
    } catch (refusal) {
      const { code, message } = refusal as TOdError;
      setToast({ type: "error", title: t("od-units:not_deleted"), message: message || t("od-common:try_again") });
      // Its panel lists the places to take it out of first.
      if (code === "team_in_use") setOpenId(deleting.id);
    }
    setIsDeleting(false);
    setDeleting(null);
  };

  const columns: DataTableColumn<TUnit>[] = [
    {
      key: "name",
      content: t("name"),
      // A team has a page of its own (FR-03), a department its settings page (TK-427).
      tdRender: (unit) =>
        opens(unit) ? (
          <Link href={pageOf(unit.id)} className={`block ${NAME_CLASS}`}>
            <bdi>{unit.name.label}</bdi>
          </Link>
        ) : (
          <span className="block max-w-md truncate text-body-xs-medium text-primary">
            <bdi>{unit.name.label}</bdi>
          </span>
        ),
    },
    ...(kind === "teams"
      ? [
          {
            key: "department",
            content: t("od-units:department"),
            tdRender: (unit: TUnit) => (
              <span className="text-body-xs-regular text-secondary">
                {unit.department ? <bdi>{unit.department.name.label}</bdi> : t("od-teams:organization")}
              </span>
            ),
          },
        ]
      : []),
    ...(kind === "departments"
      ? [
          {
            key: "code",
            content: t("od-units:code"),
            tdRender: (unit: TUnit) => <span className="text-body-xs-regular text-secondary">{unit.code}</span>,
          },
        ]
      : []),
    {
      key: "members",
      content: t("members"),
      tdRender: (unit) => <span className="text-body-xs-regular text-secondary">{unit.member_count}</span>,
    },
    ...(kind === "teams"
      ? [
          {
            key: "leads",
            content: t("od-units:leads"),
            tdRender: (unit: TUnit) => (
              <span className="block max-w-xs truncate text-body-xs-regular text-secondary">
                {unit.leads?.length ? (
                  <bdi>
                    {new Intl.ListFormat(currentLocale).format(unit.leads.map(({ display_name }) => display_name))}
                  </bdi>
                ) : (
                  <span className="text-tertiary">{t("od-units:no_lead")}</span>
                )}
              </span>
            ),
          },
        ]
      : []),
    ...(canManage
      ? [
          {
            key: "actions",
            content: "",
            padding: "trigger" as const,
            tdRender: (unit: TUnit) => (
              <div className="flex justify-end px-2 py-1">
                <Menu>
                  <MenuTrigger
                    render={
                      <IconButton
                        variant="ghost"
                        size="sm"
                        aria-label={t("od-units:more", { name: unit.name.label })}
                        icon={<Icon icon={MoreHorizontalOutline} />}
                      />
                    }
                  />
                  <MenuContent side="bottom" align="end">
                    <MenuItem
                      icon={<Icon icon={EditOutline} />}
                      label={t("od-units:rename")}
                      onClick={() => setForm({ unit })}
                    />
                    {kind === "teams" && (
                      <MenuItem
                        variant="danger"
                        icon={<Icon icon={DeleteOutline} />}
                        label={t("common.actions.delete")}
                        onClick={() => setDeleting(unit)}
                      />
                    )}
                  </MenuContent>
                </Menu>
              </div>
            ),
          },
        ]
      : []),
  ];

  const body = () => {
    if (!units && error)
      return (
        <EmptyStateCompact
          assetKey="unknown"
          title={t("od-units:could_not_load")}
          rootClassName="rounded-lg border border-subtle py-10"
          actions={[{ label: t("common.retry"), onClick: () => void mutate(), variant: "secondary" }]}
        />
      );
    if (units && found.length === 0)
      return (
        <EmptyStateCompact
          assetKey={query ? "search-compact" : "members"}
          title={query ? t("od-units:no_match") : t(`od-units:${kind}.empty`)}
          rootClassName="rounded-lg border border-subtle py-10"
        />
      );
    return <DataTable columns={columns} data={found} keyExtractor={({ id }) => id} isLoading={!units} />;
  };

  return (
    <div className="flex flex-col gap-4">
      <SettingsHeading
        variant="h5"
        title={hasTab ? undefined : t(`od-units:${kind}.title`)}
        description={t(`od-units:${kind}.about`)}
        control={
          <div className="flex items-center gap-3">
            <ExpandableSearch
              size="md"
              aria-label={t("common.search.label")}
              clearLabel={t("common.clear")}
              placeholder={t("search")}
              value={query}
              onValueChange={setQuery}
            />
            {canManage && (
              <Button
                variant="primary"
                size="md"
                stretch="auto"
                label={t(`od-units:${kind}.add`)}
                onClick={() => setForm({})}
              />
            )}
          </div>
        }
      />
      {body()}
      {open && (
        <UnitMembers
          key={open.id}
          kind={kind}
          unit={open}
          onClose={() => setOpenId(null)}
          onChanged={() => void mutate()}
        />
      )}
      {form && (
        <UnitForm
          kind={kind}
          unit={form.unit}
          onClose={() => setForm(null)}
          onSave={async (values) => {
            const saved = form.unit
              ? await unitService.rename(kind, form.unit.id, values.name)
              : await unitService.create(kind, values);
            await mutate();
            void reloadTree();
            // A new department has nobody in it, so its page with its members comes next.
            if (!form.unit && kind === "departments") router.push(pageOf(saved.id));
            else if (!form.unit) setOpenId(saved.id);
          }}
        />
      )}
      <ConfirmDialog
        isOpen={!!deleting}
        isSubmitting={isDeleting}
        title={t("od-units:delete.title")}
        content={t("od-units:delete.text", { name: deleting?.name.label ?? "" })}
        primaryButtonText={{ default: t("common.delete"), loading: t("common.deleting") }}
        handleClose={() => setDeleting(null)}
        handleSubmit={remove}
      />
    </div>
  );
}
