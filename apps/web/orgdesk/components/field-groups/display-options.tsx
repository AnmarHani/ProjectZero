// SPDX-License-Identifier: AGPL-3.0-only

import { observer } from "mobx-react";
import {
  MenuGroup,
  MenuLabel,
  MenuRadioGroup,
  MenuRadioItem,
  MenuSeparator,
  MenuSubmenu,
  MenuSubmenuContent,
  MenuSubmenuTrigger,
} from "@makeplane/propel/components/menu";
import { useTranslation } from "@plane/i18n";
import { DisplayFilterCurrentValue } from "@/components/issues/issue-layouts/filters/header/display-filters/current-value";
import type { TField } from "@/orgdesk/fields/types";
import { label } from "@/orgdesk/i18n/label";
import { fieldIdOf, fieldKeyOf, isFieldKey } from "../field-columns/keys";
import { usePageFields } from "../field-columns/use-page-fields";
import { DUE_DATE_BUCKETS, dueDateBucketOf, dueDateGroupKeyOf, isDueDateGroupKey } from "./due-date";
import { GROUPED_TYPES, isSortedType } from "./groups";

type TUse = "group" | "sort";

const offers = (use: TUse) => (field: TField) =>
  use === "group" ? GROUPED_TYPES.includes(field.type) : isSortedType(field.type);

/** The fields that a list may be grouped or sorted by, of those that the reader sees here. */
export const useOfferedFields = (use: TUse) => {
  const { fields } = usePageFields();
  return fields.filter(offers(use));
};

type Props = {
  use: TUse;
  /** `customproperty_<field ID>`, or Plane's key, or nothing. */
  value: string | null;
  onChange: (key: string) => void;
  /** A board can't group and sub-group by the same field. */
  except?: string | null;
};

/**
 * In Display, under Plane's choices of "Group by", "Sub-group by" or "Order by": the custom fields, as one more group
 * of the same choice (FR-08.5). Only where Plane offers that choice, so not in the calendar or the timeline.
 */
export const OrgdeskFieldChoices = observer(function OrgdeskFieldChoices(props: Props) {
  const { use, value, onChange, except } = props;
  const { t, currentLocale } = useTranslation();
  const fields = useOfferedFields(use).filter((field) => fieldKeyOf(field.id) !== except);
  if (fields.length === 0) return null;

  return (
    <>
      <MenuSeparator />
      <MenuGroup>
        <MenuLabel>{t("od-field-settings:title")}</MenuLabel>
        <MenuRadioGroup value={value} onValueChange={(key: string) => onChange(key)}>
          {fields.map((field) => (
            <MenuRadioItem key={field.id} value={fieldKeyOf(field.id)} label={label(field.name, currentLocale)} />
          ))}
        </MenuRadioGroup>
      </MenuGroup>
    </>
  );
});

/** Submenu offering Due date grouping by Day, Week, Month, or Year (`target_date:*`). */
export const OrgdeskDueDateChoice = observer(function OrgdeskDueDateChoice(props: {
  value: string | null;
  onChange: (key: string) => void;
  hidden?: boolean;
}) {
  const { value, onChange, hidden = false } = props;
  const { t } = useTranslation();
  if (hidden) return null;
  const activeBucket = dueDateBucketOf(value);

  return (
    <>
      <MenuSeparator />
      <MenuSubmenu>
        <MenuSubmenuTrigger
          label={t("od-filters:due_date")}
          trailing={
            activeBucket ? (
              <DisplayFilterCurrentValue>{t(`od-filters:due_date_bucket.${activeBucket}`)}</DisplayFilterCurrentValue>
            ) : undefined
          }
        />
        <MenuSubmenuContent>
          <MenuRadioGroup
            value={isDueDateGroupKey(value) ? value : null}
            onValueChange={(key: string) => onChange(key)}
          >
            {DUE_DATE_BUCKETS.map((bucket) => (
              <MenuRadioItem
                key={bucket}
                value={dueDateGroupKeyOf(bucket)}
                label={t(`od-filters:due_date_bucket.${bucket}`)}
              />
            ))}
          </MenuRadioGroup>
        </MenuSubmenuContent>
      </MenuSubmenu>
    </>
  );
});

/** The name of the custom field or due-date bucket that a list is grouped or sorted by, beside the choice in Display. */
export const OrgdeskFieldChoiceName = observer(function OrgdeskFieldChoiceName({ value }: { value: string | null }) {
  const { t, currentLocale } = useTranslation();
  const { byId } = usePageFields();
  const dueBucket = dueDateBucketOf(value);
  if (dueBucket) {
    return (
      <DisplayFilterCurrentValue>
        {t("od-filters:due_date_current", { bucket: t(`od-filters:due_date_bucket.${dueBucket}`) })}
      </DisplayFilterCurrentValue>
    );
  }
  const field = value && isFieldKey(value) ? byId[fieldIdOf(value)] : undefined;
  return field ? <DisplayFilterCurrentValue>{label(field.name, currentLocale)}</DisplayFilterCurrentValue> : null;
});
