// SPDX-License-Identifier: AGPL-3.0-only

import { CheckboxField } from "@makeplane/propel/components/checkbox-field";
import { useTranslation } from "@plane/i18n";
import { useFields } from "@/projectzero/fields/use-fields";
import { label } from "@/projectzero/i18n/label";
import { COLUMNS, FIELD_PREFIX, MOST_COLUMNS } from "./options";

type Props = { projectId: string; chosen: string[]; onChange: (columns: string[]) => void };

/** Too long for a cell, or nothing that paper can show. */
const LEFT_OUT = new Set(["long_text", "file"]);

/** The columns of the tasks: dates and status, and the custom fields that the person may see. */
export function ColumnPicker({ projectId, chosen, onChange }: Props) {
  const { t, currentLocale } = useTranslation();
  const { fields } = useFields({ project: projectId });
  const offered = [
    ...COLUMNS.map((key) => ({ key: key as string, name: t(`pz-reports:columns.${key}`) })),
    ...fields
      .filter((field) => !field.hidden_at && !LEFT_OUT.has(field.type))
      .map((field) => ({ key: FIELD_PREFIX + field.id, name: label(field.name, currentLocale) })),
  ];
  // One that is gone since the last report would only take the room of another.
  const kept = chosen.filter((key) => offered.some((column) => column.key === key));
  return (
    <fieldset className="flex min-w-0 flex-col">
      <legend className="mb-2 text-body-xs-medium text-secondary">{t("pz-reports:columns.title")}</legend>
      <div className="grid grid-cols-2 gap-x-4 gap-y-2">
        {offered.map(({ key, name }) => (
          <CheckboxField
            key={key}
            size="md"
            label={name}
            checked={kept.includes(key)}
            disabled={kept.length >= MOST_COLUMNS && !kept.includes(key)}
            onCheckedChange={(isOn) => onChange(isOn ? [...kept, key] : kept.filter((each) => each !== key))}
          />
        ))}
      </div>
    </fieldset>
  );
}
