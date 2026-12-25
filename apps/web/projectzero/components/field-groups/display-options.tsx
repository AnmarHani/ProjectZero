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
import { label } from "@/projectzero/i18n/label";
import { fieldIdOf, fieldKeyOf, isFieldKey } from "../field-columns/keys";
import { usePageFields } from "../field-columns/use-page-fields";
import { DUE_DATE_BUCKETS, dueDateBucketOf, dueDateGroupKeyOf, isDueDateGroupKey } from "./due-date";
import { groupableFields, sortableFields } from "../field-grouping/options";

type TUse = "group" | "sort";

/** The fields that a list may be grouped or sorted by, of those that the reader sees here. */
export const useOfferedFields = (use: TUse) => {
  const { fields } = usePageFields();
  return use === "group" ? groupableFields(fields) : sortableFields(fields);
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
 * of the same choice. Only where Plane offers that choice, so not in the calendar or the timeline.
 */
export const ProjectZeroFieldChoices = observer(function ProjectZeroFieldChoices(props: Props) {
  const { use, value, onChange, except } = props;
  const { t, currentLocale } = useTranslation();
  const fields = useOfferedFields(use).filter((field) => fieldKeyOf(field.id) !== except);
  const offerTeam = use === "group" && except !== "team";
  if (!offerTeam && !fields.length) return null;

  return (
    <>
      <MenuSeparator />
      <MenuGroup>
        {offerTeam && (
          <MenuRadioGroup value={value} onValueChange={(key: string) => onChange(key)}>
            <MenuRadioItem value="team" label={t("pz-team-work:team")} />
          </MenuRadioGroup>
        )}
        {!!fields.length && <MenuLabel>{t("pz-field-settings:title")}</MenuLabel>}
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
export const ProjectZeroDueDateChoice = observer(function ProjectZeroDueDateChoice(props: {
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
          label={t("pz-filters:due_date")}
          trailing={
            activeBucket ? (
              <DisplayFilterCurrentValue>{t(`pz-filters:due_date_bucket.${activeBucket}`)}</DisplayFilterCurrentValue>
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
                label={t(`pz-filters:due_date_bucket.${bucket}`)}
              />
            ))}
          </MenuRadioGroup>
        </MenuSubmenuContent>
      </MenuSubmenu>
    </>
  );
});

/** The name of the custom field or due-date bucket that a list is grouped or sorted by, beside the choice in Display. */
export const ProjectZeroFieldChoiceName = observer(function ProjectZeroFieldChoiceName({
  value,
}: {
  value: string | null;
}) {
  const { t, currentLocale } = useTranslation();
  const { byId } = usePageFields();
  const dueBucket = dueDateBucketOf(value);
  if (value === "team") return <DisplayFilterCurrentValue>{t("pz-team-work:team")}</DisplayFilterCurrentValue>;
  if (dueBucket) {
    return (
      <DisplayFilterCurrentValue>
        {t("pz-filters:due_date_current", { bucket: t(`pz-filters:due_date_bucket.${dueBucket}`) })}
      </DisplayFilterCurrentValue>
    );
  }
  const field = value && isFieldKey(value) ? byId[fieldIdOf(value)] : undefined;
  return field ? <DisplayFilterCurrentValue>{label(field.name, currentLocale)}</DisplayFilterCurrentValue> : null;
});
