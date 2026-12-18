// SPDX-License-Identifier: AGPL-3.0-only

import { useEffect, useState } from "react";
import { observer } from "mobx-react";
import { Button } from "@makeplane/propel/components/button";
import { Row } from "@plane/blocks/layout";
import { Loader } from "@plane/blocks/skeleton";
import { useTranslation } from "@plane/i18n";
import type { TIssue } from "@plane/types";
import { cn } from "@plane/utils";
import { FieldInput } from "@/orgdesk/components/forms/field-input";
import { FIELD_ICONS } from "@/orgdesk/fields/icons";
import type { TField } from "@/orgdesk/fields/types";
import { FieldValueChip } from "@/orgdesk/fields/value-chip";
import { label } from "@/orgdesk/i18n/label";
import { useOrgdesk } from "@/orgdesk/store/use-orgdesk";
import { fieldIdOf } from "./keys";
import type { TFieldKey } from "./keys";
import { usePageFields } from "./use-page-fields";

const isNumeric = ({ type }: TField) => type === "number" || type === "money" || type === "progress";

/** The head of a column of a custom field in Plane's table. It cannot sort. */
export const OrgdeskFieldHeader = observer(function OrgdeskFieldHeader({ fieldKey }: { fieldKey: TFieldKey }) {
  const { currentLocale } = useTranslation();
  const field = usePageFields().byId[fieldIdOf(fieldKey)];
  const Glyph = field && FIELD_ICONS[field.type];
  return (
    <th
      tabIndex={0}
      className="h-11 min-w-36 border-e-[0.5px] border-b-[0.5px] border-subtle bg-layer-1 py-1 text-body-xs-medium nth-last-2:border-e-0"
    >
      {field && Glyph && (
        <Row
          className={cn(
            "flex w-full items-center gap-1.5 py-2 text-body-xs-regular text-secondary",
            isNumeric(field) && "justify-end"
          )}
        >
          <Glyph className="size-4 shrink-0 text-placeholder" />
          <span className="truncate">{label(field.name, currentLocale)}</span>
        </Row>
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
export const OrgdeskFieldCell = observer(function OrgdeskFieldCell({ issue, fieldKey, disabled }: Props) {
  const field = usePageFields().byId[fieldIdOf(fieldKey)];
  return (
    <td
      tabIndex={0}
      className="h-11 min-w-36 border-e-[0.5px] border-subtle text-body-xs-regular after:absolute after:-bottom-px after:w-full after:border-b-[0.5px] after:border-subtle nth-last-2:border-e-0"
    >
      {field && <FieldValue issue={issue} field={field} disabled={disabled} />}
    </td>
  );
});

const FieldValue = observer(function FieldValue({
  issue,
  field,
  disabled,
}: Omit<Props, "fieldKey"> & { field: TField }) {
  const { t } = useTranslation();
  const { fieldValues } = useOrgdesk();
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
          void fieldValues.save(issue.id, { [field.id]: next }).then((refused) => setError(refused[field.id]))
        }
      />
    </div>
  );
});
