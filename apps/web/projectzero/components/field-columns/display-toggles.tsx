// SPDX-License-Identifier: AGPL-3.0-only

import { observer } from "mobx-react";
import { Menu as BaseMenu } from "@base-ui/react/menu";
import { MenuGroup, MenuLabel } from "@makeplane/propel/components/menu";
import { Toggle, ToggleLabel } from "@makeplane/propel/elements/toggle";
import { ISSUE_DISPLAY_PROPERTIES_KEYS } from "@plane/constants";
import { useTranslation } from "@plane/i18n";
import type { IIssueDisplayProperties } from "@plane/types";
import { FieldsNotLoaded } from "@/projectzero/components/item-fields/could-not-load";
import { FIELD_ICONS } from "@/projectzero/fields/icons";
import { label } from "@/projectzero/i18n/label";
import { OWN_COLUMNS, fieldKeyOf } from "./keys";
import { OWN } from "./own-columns";
import { usePageFields } from "./use-page-fields";

type Props = {
  /** Plane's own properties that the layout offers. */
  offered: (keyof IIssueDisplayProperties)[];
  displayProperties: IIssueDisplayProperties;
  handleUpdate: (updated: Partial<IIssueDisplayProperties>) => void;
};

/**
 * In Display, under Plane's own properties: one toggle per custom field that the person sees here. Only where Plane
 * offers all of its properties, so not in the calendar, the timeline or the sub-work items.
 */
export const ProjectZeroFieldToggles = observer(function ProjectZeroFieldToggles(props: Props) {
  const { offered, displayProperties, handleUpdate } = props;
  const { t, currentLocale } = useTranslation();
  const { fields, error, reload } = usePageFields();
  if (!ISSUE_DISPLAY_PROPERTIES_KEYS.every((key) => offered.includes(key))) return null;

  return (
    <MenuGroup>
      <div className="flex w-72 flex-wrap items-center gap-2 px-2 py-1">
        {OWN_COLUMNS.map((key) => {
          const isSelected = displayProperties[key] === true;
          return (
            <BaseMenu.CheckboxItem
              key={key}
              checked={isSelected}
              closeOnClick={false}
              onCheckedChange={(checked) => handleUpdate({ [key]: checked })}
              render={<Toggle size="sm" render={<div />} data-pressed={isSelected ? "" : undefined} />}
            >
              <ToggleLabel>{t(OWN[key].label)}</ToggleLabel>
            </BaseMenu.CheckboxItem>
          );
        })}
      </div>
      {!!fields.length && <MenuLabel>{t("pz-field-settings:title")}</MenuLabel>}
      {error ? (
        <div className="w-72 px-2 pt-0.5 pb-1.5">
          <FieldsNotLoaded retry={reload} />
        </div>
      ) : (
        <div className="flex w-72 flex-wrap items-center gap-2 px-2 pt-0.5 pb-1.5">
          {fields.map((field) => {
            const key = fieldKeyOf(field.id);
            const isSelected = displayProperties[key] === true;
            return (
              <BaseMenu.CheckboxItem
                key={key}
                checked={isSelected}
                closeOnClick={false}
                onCheckedChange={(checked) => handleUpdate({ [key]: checked })}
                render={<Toggle size="sm" render={<div />} data-pressed={isSelected ? "" : undefined} />}
              >
                <ToggleLabel>{label(field.name, currentLocale)}</ToggleLabel>
              </BaseMenu.CheckboxItem>
            );
          })}
        </div>
      )}
    </MenuGroup>
  );
});

/** The same fields for the column picker of Plane's table, after its own columns. */
export const useFieldColumnOptions = () => {
  const { t, currentLocale } = useTranslation();
  const { fields } = usePageFields();
  return [
    ...OWN_COLUMNS.map((key) => {
      const { label: name, icon: Glyph } = OWN[key];
      return { key, label: t(name), icon: undefined, glyph: <Glyph className="size-4 shrink-0 text-secondary" /> };
    }),
    ...fields.map((field) => {
      const Glyph = FIELD_ICONS[field.type];
      return {
        key: fieldKeyOf(field.id),
        label: label(field.name, currentLocale),
        icon: undefined,
        glyph: <Glyph className="size-4 shrink-0 text-secondary" />,
      };
    }),
  ];
};
