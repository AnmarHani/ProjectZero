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
import { isEmptyValue } from "@/projectzero/fields/format";
import { FIELD_ICONS } from "@/projectzero/fields/icons";
import type { TField, TFieldValue } from "@/projectzero/fields/types";
import { FieldValueChip } from "@/projectzero/fields/value-chip";
import { label } from "@/projectzero/i18n/label";
import { useProjectZero } from "@/projectzero/store/use-projectzero";
import { useEffortValue } from "@/projectzero/effort/columns";
import { useTaskTeam } from "@/projectzero/team-work/use-teams";
import { Chip } from "@/projectzero/components/requests/chip";
import { EFFORT_COLUMN, LOGGED_COLUMN, OWN_COLUMNS, TEAM_COLUMN, fieldIdOf, shownFieldKeys } from "./keys";
import { OWN } from "./own-columns";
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
  const { t, currentLocale } = useTranslation();
  const { fieldValues } = useProjectZero();
  const { fields, byId } = usePageFields();
  const shown = shownFieldKeys(displayProperties, fields).filter((key) => !OWN[key]);
  const { data } = useTaskTeam(displayProperties?.[TEAM_COLUMN] ? issueId : undefined);
  const own = {
    [TEAM_COLUMN]: data?.team?.label,
    [EFFORT_COLUMN]: useEffortValue(displayProperties?.[EFFORT_COLUMN] ? issueId : undefined, "estimate"),
    [LOGGED_COLUMN]: useEffortValue(displayProperties?.[LOGGED_COLUMN] ? issueId : undefined, "logged"),
  };
  const entries = OWN_COLUMNS.flatMap<WorkItemPropertyEntry>((key) => {
    const value = own[key];
    if (!value) return [];
    const { icon: Glyph, label: nameKey } = OWN[key];
    const name = t(nameKey);
    return {
      key,
      hidePriority: getWorkItemPropertyHidePriority(key),
      measureKey: value,
      chip: <Chip icon={<Glyph className="size-3.5" />} label={value} tooltip={name} />,
      menuRow: { icon: <Icon icon={Glyph} />, label: name, preview: <bdi>{value}</bdi>, disabled: true },
    };
  });
  const isShown = shown.length > 0;

  useEffect(() => {
    if (isShown) fieldValues.want(issueId);
  }, [isShown, fieldValues, issueId]);

  const values = isShown ? fieldValues.valuesOf(issueId) : undefined;
  if (!values) return entries;
  return entries.concat(
    shown.flatMap<WorkItemPropertyEntry>((key) => {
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
    })
  );
};
