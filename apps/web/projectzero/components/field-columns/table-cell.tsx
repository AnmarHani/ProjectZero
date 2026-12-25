// SPDX-License-Identifier: AGPL-3.0-only

import { storedType } from "@/projectzero/fields/types";
import { useEffect, useState } from "react";
import { observer } from "mobx-react";
import { Button } from "@makeplane/propel/components/button";
import { Menu, MenuContent, MenuItem, MenuTrigger } from "@makeplane/propel/components/menu";
import {
  ChevronDownOutline,
  EraserOutline,
  SortAscendingOutline,
  SortDescendingOutline,
} from "@makeplane/propel/icons";
import { Row } from "@plane/blocks/layout";
import { Loader } from "@plane/blocks/skeleton";
import { useTranslation } from "@plane/i18n";
import type { IIssueDisplayFilterOptions, TIssue, TIssueOrderByOptions } from "@plane/types";
import { cn } from "@plane/utils";
import useLocalStorage from "@/hooks/use-local-storage";
import { FieldInput } from "@/projectzero/components/forms/field-input";
import { FIELD_ICONS } from "@/projectzero/fields/icons";
import type { TField } from "@/projectzero/fields/types";
import { FieldValueChip } from "@/projectzero/fields/value-chip";
import { label } from "@/projectzero/i18n/label";
import { useProjectZero } from "@/projectzero/store/use-projectzero";
import { isSortedType } from "../field-groups/groups";
import { LoggedValue } from "@/projectzero/effort/columns";
import { EffortInput } from "@/projectzero/effort/effort-input";
import { TeamValue } from "@/projectzero/team-work/team-row";
import { EFFORT_COLUMN, LOGGED_COLUMN, TEAM_COLUMN, fieldIdOf } from "./keys";
import type { TFieldKey } from "./keys";
import { OWN } from "./own-columns";
import { usePageFields } from "./use-page-fields";

const isNumeric = (field: TField) => {
  const type = storedType(field);
  return type === "number" || type === "money" || type === "progress";
};

type HeaderProps = {
  fieldKey: TFieldKey;
  orderBy: TIssueOrderByOptions | undefined;
  onUpdate?: (update: Partial<IIssueDisplayFilterOptions>) => void;
};

export const ProjectZeroFieldHeader = observer(function ProjectZeroFieldHeader({
  fieldKey,
  orderBy,
  onUpdate,
}: HeaderProps) {
  const { t, currentLocale } = useTranslation();
  const field = usePageFields().byId[fieldIdOf(fieldKey)];
  const Glyph = field && FIELD_ICONS[field.type];
  const sortable = !!onUpdate && field && isSortedType(field.type);
  const descending: TIssueOrderByOptions = `-${fieldKey}`;
  const active = orderBy === fieldKey || orderBy === descending;
  const SortIcon = orderBy === fieldKey ? SortAscendingOutline : SortDescendingOutline;
  // Keep Plane's own column indicators in sync when the sort moves to a field.
  const { setValue: setSelected } = useLocalStorage("spreadsheetViewSorting", "");
  const { setValue: setProperty } = useLocalStorage("spreadsheetViewActiveSortingProperty", "");
  const sort = (order_by: TIssueOrderByOptions) => {
    setSelected("");
    setProperty("");
    onUpdate?.({ order_by });
  };
  const own = OWN[fieldKey];
  const heading = own ? (
    <Row className="flex w-full items-center gap-1.5 py-2 text-body-xs-regular text-secondary">
      <own.icon className="size-4 shrink-0 text-placeholder" />
      <span className="truncate">{t(own.label)}</span>
    </Row>
  ) : (
    field &&
    Glyph && (
      <Row
        className={cn(
          "flex w-full items-center gap-1.5 py-2 text-body-xs-regular text-secondary",
          isNumeric(field) && "justify-end"
        )}
      >
        <Glyph className="size-4 shrink-0 text-placeholder" />
        <span className="truncate">{label(field.name, currentLocale)}</span>
        {active && <SortIcon className="size-3 shrink-0" />}
        {sortable && <ChevronDownOutline className="size-3 shrink-0" aria-hidden />}
      </Row>
    )
  );
  return (
    <th
      tabIndex={sortable ? -1 : 0}
      aria-sort={active ? (orderBy === fieldKey ? "ascending" : "descending") : undefined}
      className="h-11 min-w-36 border-e-[0.5px] border-b-[0.5px] border-subtle bg-layer-1 py-1 text-body-xs-medium nth-last-2:border-e-0"
    >
      {sortable ? (
        <Menu>
          <MenuTrigger
            render={
              <button type="button" className="clickable w-full cursor-pointer">
                {heading}
              </button>
            }
          />
          <MenuContent side="bottom" align="start">
            <MenuItem
              icon={<SortAscendingOutline />}
              label={t("common.order_by.asc")}
              selected={orderBy === fieldKey}
              onClick={() => sort(fieldKey)}
            />
            <MenuItem
              icon={<SortDescendingOutline />}
              label={t("common.order_by.desc")}
              selected={orderBy === descending}
              onClick={() => sort(descending)}
            />
            {active && (
              <MenuItem
                icon={<EraserOutline />}
                label={t("common.actions.clear_sorting")}
                onClick={() => sort("-created_at")}
              />
            )}
          </MenuContent>
        </Menu>
      ) : (
        heading
      )}
    </th>
  );
});

type Props = {
  issue: TIssue;
  fieldKey: TFieldKey;
  /** The person may not change this item. */
  disabled: boolean;
};

/** The value of a custom field in a row of Plane's table. Whoever may change it does so in place. */
export const ProjectZeroFieldCell = observer(function ProjectZeroFieldCell({ issue, fieldKey, disabled }: Props) {
  const { byId, formulaIds } = usePageFields();
  const field = byId[fieldIdOf(fieldKey)];
  return (
    <td
      tabIndex={0}
      className="h-11 min-w-36 border-e-[0.5px] border-subtle text-body-xs-regular after:absolute after:-bottom-px after:w-full after:border-b-[0.5px] after:border-subtle nth-last-2:border-e-0"
    >
      {fieldKey === TEAM_COLUMN && (
        <Row>
          <TeamValue issueId={issue.id} />
        </Row>
      )}
      {fieldKey === EFFORT_COLUMN && <EffortInput issueId={issue.id} compact="cell" disabled={disabled} />}
      {fieldKey === LOGGED_COLUMN && (
        <Row>
          <LoggedValue issueId={issue.id} />
        </Row>
      )}
      {field && <FieldValue issue={issue} field={field} disabled={disabled} formulaIds={formulaIds} />}
    </td>
  );
});

const FieldValue = observer(function FieldValue({
  issue,
  field,
  formulaIds,
  disabled,
}: Omit<Props, "fieldKey"> & { field: TField; formulaIds: string[] }) {
  const { t } = useTranslation();
  const { fieldValues } = useProjectZero();
  const [error, setError] = useState<string>();
  useEffect(() => fieldValues.want(issue.id), [fieldValues, issue.id]);

  const values = fieldValues.valuesOf(issue.id);
  const value = values?.[field.id];
  const frame = "h-11 w-full border-b-[0.5px] border-subtle";
  const look = cn(
    frame,
    "flex items-center group-[.selected-issue-row]:bg-accent-primary/5 hover:bg-layer-transparent-hover group-[.selected-issue-row]:hover:bg-accent-primary/10",
    isNumeric(field) && "justify-end"
  );

  if (!values)
    return fieldValues.couldNotLoad(issue.id) ? (
      <Row className={look}>
        <Button
          variant="ghost"
          size="sm"
          stretch="auto"
          label={t("common.retry")}
          onClick={() => fieldValues.want(issue.id)}
        />
      </Row>
    ) : (
      <Loader className={cn(look, "px-page-x")}>
        <Loader.Item height="12px" width="60%" />
      </Loader>
    );

  if (disabled || !field.can_edit)
    return (
      <Row className={look}>
        <FieldValueChip field={field} value={value} />
      </Row>
    );

  return (
    <div className={cn(frame, isNumeric(field) && "text-end")}>
      <FieldInput
        compact="cell"
        field={field}
        projectId={issue.project_id ?? undefined}
        itemId={issue.id}
        value={value}
        error={error}
        onChange={(next) =>
          void fieldValues
            .save(issue.id, { [field.id]: next }, formulaIds)
            .then((refused) => setError(refused[field.id]))
        }
      />
    </div>
  );
});
