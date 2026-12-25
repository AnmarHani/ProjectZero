// SPDX-License-Identifier: AGPL-3.0-only

import { useState } from "react";
import { Button } from "@makeplane/propel/components/button";
import { Icon } from "@makeplane/propel/components/icon";
import { IconButton } from "@makeplane/propel/components/icon-button";
import { Menu, MenuContent, MenuItem, MenuTrigger } from "@makeplane/propel/components/menu";
import { DeleteOutline, EditOutline, MoreHorizontalOutline } from "@makeplane/propel/icons";
import { useTranslation } from "@plane/i18n";
import { renderFormattedDate } from "@plane/utils";
import { DataTable } from "@/components/common/data-table";
import type { DataTableColumn } from "@/components/common/data-table";
import { FIELD_ICONS } from "@/projectzero/fields/icons";
import type { TField } from "@/projectzero/fields/types";
import { useRoleNames } from "./role-select";

type TColumn = DataTableColumn<TField>;

const textColumn = (key: string, content: string, textOf: (field: TField) => string): TColumn => ({
  key,
  content,
  tdRender: (field) => <span className="text-body-xs-regular text-secondary">{textOf(field)}</span>,
});

const TypeCell = ({ type }: Pick<TField, "type">) => {
  const { t } = useTranslation();
  return (
    <span className="flex items-center gap-1.5 text-body-xs-regular text-secondary">
      <Icon icon={FIELD_ICONS[type]} tint="tertiary" />
      {t(`pz-field-settings:type.${type}`)}
    </span>
  );
};

type ListProps = {
  /** Undefined while they are loading. */
  fields: TField[] | undefined;
  /** Whether the person may change this field. */
  canChange: (field: TField) => boolean;
  onEdit: (field: TField) => void;
  onDelete: (field: TField) => void;
};

/** The fields that work items of the project have, with who sees and who changes their values. */
export function FieldList({ fields, canChange, onEdit, onDelete }: ListProps) {
  const { t } = useTranslation();
  const namesOf = useRoleNames();

  const columns: TColumn[] = [
    {
      key: "name",
      content: t("name"),
      tdRender: (field) => (
        <span className="flex flex-col items-start">
          {canChange(field) ? (
            <button
              type="button"
              onClick={() => onEdit(field)}
              className="max-w-56 cursor-pointer truncate rounded-xs text-body-xs-medium text-primary outline-none hover:underline focus-visible:ring-2 focus-visible:ring-accent-strong"
            >
              {field.name.label}
            </button>
          ) : (
            <span className="max-w-56 truncate text-body-xs-medium text-primary">{field.name.label}</span>
          )}
          {field.required && (
            // The cell cuts off what reaches below its last line, such as the dots of an Arabic letter.
            <span className="pb-0.5 text-caption-md-regular text-tertiary">
              {t("pz-field-settings:required.title")}
            </span>
          )}
        </span>
      ),
    },
    { key: "type", content: t("pz-field-settings:type.title"), tdRender: ({ type }) => <TypeCell type={type} /> },
    textColumn("used_in", t("pz-field-settings:used_in.title"), ({ scope }) =>
      t(`pz-field-settings:used_in.${scope.kind === "organization" ? "organization" : "project"}`)
    ),
    // Whoever may change a value also sees it.
    textColumn("view", t("pz-field-settings:roles.view"), ({ view_roles, edit_roles }) =>
      namesOf(view_roles.length > 0 ? [...view_roles, ...edit_roles] : [])
    ),
    textColumn("edit", t("pz-field-settings:roles.edit"), (field) =>
      field.type === "formula" ? t("pz-field-settings:formula.computed") : namesOf(field.edit_roles)
    ),
    {
      key: "actions",
      content: "",
      padding: "trigger",
      tdRender: (field) =>
        canChange(field) && (
          <div className="flex justify-end px-2 py-1">
            <Menu>
              <MenuTrigger
                render={
                  <IconButton
                    variant="ghost"
                    size="sm"
                    aria-label={t("pz-request-types:more", { name: field.name.label })}
                    icon={<Icon icon={MoreHorizontalOutline} />}
                  />
                }
              />
              <MenuContent side="bottom" align="end">
                <MenuItem
                  icon={<Icon icon={EditOutline} />}
                  label={t("common.actions.edit")}
                  onClick={() => onEdit(field)}
                />
                <MenuItem
                  variant="danger"
                  icon={<Icon icon={DeleteOutline} />}
                  label={t("common.actions.delete")}
                  onClick={() => onDelete(field)}
                />
              </MenuContent>
            </Menu>
          </div>
        ),
    },
  ];
  return <DataTable columns={columns} data={fields ?? []} keyExtractor={({ id }) => id} isLoading={!fields} />;
}

type DeletedProps = {
  fields: TField[];
  canChange: (field: TField) => boolean;
  onRestore: (field: TField) => Promise<void>;
};

/** Those that can still come back, with the day until which that is so. */
export function DeletedFields({ fields, canChange, onRestore }: DeletedProps) {
  const { t } = useTranslation();
  const [busy, setBusy] = useState<string | null>(null);
  const restore = async (field: TField) => {
    setBusy(field.id);
    await onRestore(field);
    setBusy(null);
  };
  const columns: TColumn[] = [
    {
      key: "name",
      content: t("name"),
      tdRender: ({ name }) => <span className="text-body-xs-medium text-primary">{name.label}</span>,
    },
    { key: "type", content: t("pz-field-settings:type.title"), tdRender: ({ type }) => <TypeCell type={type} /> },
    {
      key: "purge_at",
      content: t("pz-field-settings:deleted.until"),
      tdRender: (field) => (
        <span className="text-body-xs-regular text-secondary">{renderFormattedDate(field.purge_at)}</span>
      ),
    },
    {
      key: "actions",
      content: "",
      padding: "trigger",
      tdRender: (field) =>
        canChange(field) && (
          <div className="flex justify-end px-2 py-1">
            <Button
              variant="secondary"
              size="sm"
              stretch="auto"
              label={t("pz-field-settings:deleted.restore")}
              aria-label={t("pz-field-settings:deleted.restore_one", { name: field.name.label })}
              loading={busy === field.id}
              onClick={() => void restore(field)}
            />
          </div>
        ),
    },
  ];
  return <DataTable columns={columns} data={fields} keyExtractor={({ id }) => id} />;
}
