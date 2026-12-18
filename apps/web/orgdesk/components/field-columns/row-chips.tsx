// SPDX-License-Identifier: AGPL-3.0-only

import { useEffect } from "react";
import { Icon } from "@makeplane/propel/components/icon";
import { Tooltip } from "@makeplane/propel/components/tooltip";
import { Pill } from "@makeplane/propel/elements/pill";
import type { WorkItemPropertyEntry } from "@plane/blocks/work-item-properties";
import { getWorkItemPropertyHidePriority } from "@plane/blocks/work-item-properties";
import { useTranslation } from "@plane/i18n";
import type { IIssueDisplayProperties } from "@plane/types";
import { usePlatformOS } from "@/hooks/use-platform-os";
import { isEmptyValue } from "@/orgdesk/fields/format";
import { FIELD_ICONS } from "@/orgdesk/fields/icons";
import type { TField, TFieldValue } from "@/orgdesk/fields/types";
import { FieldValueChip } from "@/orgdesk/fields/value-chip";
import { label } from "@/orgdesk/i18n/label";
import { useOrgdesk } from "@/orgdesk/store/use-orgdesk";
import { fieldIdOf, shownFieldKeys } from "./keys";
import { usePageFields } from "./use-page-fields";

type ChipProps = { field: TField; value: TFieldValue; name: string };

/** Only to be read, like Plane's chips that cannot be pressed. */
function FieldChip({ field, value, name }: ChipProps) {
  const { isMobile } = usePlatformOS();
  const content =
    field.type === "labels" ? (
      <span className="flex">
        <span className="sr-only">{name}</span>
        <FieldValueChip field={field} value={value} />
      </span>
    ) : (
      <Pill
        size="sm"
        variant="outline"
        render={(pillProps) => {
          const { type: _buttonType, ...spanProps } = pillProps as typeof pillProps & { type?: string };
          return <span {...spanProps} className={`${spanProps.className ?? ""} cursor-[inherit]`} />;
        }}
      >
        {/* An amount shows its currency already. */}
        {field.type !== "money" && <Icon icon={FIELD_ICONS[field.type]} />}
        <span className="sr-only">{name}</span>
        <FieldValueChip field={field} value={value} />
      </Pill>
    );
  return (
    <Tooltip label={name} disabled={isMobile}>
      {content}
    </Tooltip>
  );
}

/**
 * One chip per custom field that is switched on and has a value, for the row of a list or the card of a board. They
 * come after Plane's own, which stay on the row longer when it gets narrow.
 */
export const useFieldChipEntries = (
  issueId: string,
  displayProperties: IIssueDisplayProperties | undefined
): WorkItemPropertyEntry[] => {
  const { currentLocale } = useTranslation();
  const { fieldValues } = useOrgdesk();
  const { fields, byId } = usePageFields();
  const shown = shownFieldKeys(displayProperties, fields);
  const isShown = shown.length > 0;

  useEffect(() => {
    if (isShown) fieldValues.want(issueId);
  }, [isShown, fieldValues, issueId]);

  const values = isShown ? fieldValues.valuesOf(issueId) : undefined;
  if (!values) return [];
  return shown.flatMap((key) => {
    const field = byId[fieldIdOf(key)];
    const value = values[field.id];
    if (isEmptyValue(value)) return [];
    const name = label(field.name, currentLocale);
    return {
      key,
      hidePriority: getWorkItemPropertyHidePriority(key),
      measureKey: `${currentLocale}:${JSON.stringify(value)}`,
      chip: <FieldChip field={field} value={value} name={name} />,
      menuRow: {
        icon: <Icon icon={FIELD_ICONS[field.type]} />,
        label: name,
        preview: <FieldValueChip field={field} value={value} />,
        disabled: true,
      },
    };
  });
};
