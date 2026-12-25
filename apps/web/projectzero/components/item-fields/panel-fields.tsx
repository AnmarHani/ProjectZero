// SPDX-License-Identifier: AGPL-3.0-only

import { useEffect, useState } from "react";
import { omit } from "lodash-es";
import { observer } from "mobx-react";
import { Loader } from "@plane/blocks/skeleton";
import { useTranslation } from "@plane/i18n";
import { SidebarPropertyListItem } from "@/components/common/layout/sidebar/property-list-item";
import { IssueDetailSidebarGroup } from "@/components/issues/issue-detail/sidebar-group";
import { FieldInput } from "@/projectzero/components/forms/field-input";
import type { TAnswerErrors } from "@/projectzero/components/forms/types";
import { isEmptyValue } from "@/projectzero/fields/format";
import { FIELD_ICONS } from "@/projectzero/fields/icons";
import type { TField, TFieldValue } from "@/projectzero/fields/types";
import { useFields } from "@/projectzero/fields/use-fields";
import { label } from "@/projectzero/i18n/label";
import { useProjectZero } from "@/projectzero/store/use-projectzero";
import { FieldsNotLoaded } from "./could-not-load";

type Props = {
  projectId: string;
  issueId: string;
  /** The person may not change this item. */
  disabled: boolean;
};

/** The custom fields of an item as a group of Plane's Properties, on its page and in the peek view. */
export const ProjectZeroPanelFields = observer(function ProjectZeroPanelFields({
  projectId,
  issueId,
  disabled,
}: Props) {
  const { t, currentLocale } = useTranslation();
  const { fieldValues } = useProjectZero();
  const { fields, formulaIds, error, reload } = useFields({ project: projectId });
  const [errors, setErrors] = useState<TAnswerErrors>({});

  // Nothing is asked about an item of a project without fields.
  const hasFields = fields.length > 0;
  useEffect(() => {
    if (hasFields) fieldValues.want(issueId);
  }, [hasFields, fieldValues, issueId]);
  if (!error && !hasFields) return null;

  const values = fieldValues.valuesOf(issueId);
  const save = async (field: TField, value: TFieldValue) => {
    const refused = await fieldValues.save(issueId, { [field.id]: value }, formulaIds);
    setErrors((old) => ({ ...omit(old, field.id), ...refused }));
  };

  const rows = () => {
    if (error) return <FieldsNotLoaded retry={reload} />;
    if (!values && fieldValues.couldNotLoad(issueId))
      return <FieldsNotLoaded retry={() => fieldValues.want(issueId)} />;
    return fields.map((field) => {
      const value = values?.[field.id];
      const isReadOnly = disabled || !field.can_edit;
      return (
        <SidebarPropertyListItem
          key={field.id}
          icon={FIELD_ICONS[field.type]}
          label={label(field.name, currentLocale)}
          // A value that cannot be changed is there to be read, and the colour of a disabled control is too faint for that.
          childrenClassName={isReadOnly && !isEmptyValue(value) ? "[--txt-disabled:var(--txt-primary)]" : undefined}
        >
          {values ? (
            <FieldInput
              compact
              field={field}
              projectId={projectId}
              itemId={issueId}
              value={value}
              error={errors[field.id]}
              disabled={isReadOnly}
              onChange={(next) => void save(field, next)}
            />
          ) : (
            <Loader className="w-full px-2">
              <Loader.Item height="16px" width="60%" />
            </Loader>
          )}
        </SidebarPropertyListItem>
      );
    });
  };

  return (
    <>
      <div className="w-full border-t border-subtle" />
      <IssueDetailSidebarGroup label={t("pz-field-settings:title")}>{rows()}</IssueDetailSidebarGroup>
    </>
  );
});
