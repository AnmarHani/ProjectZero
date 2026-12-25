// SPDX-License-Identifier: AGPL-3.0-only

import { CheckboxField } from "@makeplane/propel/components/checkbox-field";
import { Loader } from "@plane/blocks/skeleton";
import { useTranslation } from "@plane/i18n";
import { CouldNotLoad } from "@/projectzero/components/could-not-load";
import { MOST_CARDS } from "./options";
import { useReportWidgets } from "./use-reports";

type Props = { projectId: string; chosen: string[]; onChange: (cards: string[]) => void };

/** Widgets of the dashboards that the person may open. In the report they show this project and its days only. */
export function WidgetPicker({ projectId, chosen, onChange }: Props) {
  const { t } = useTranslation();
  const { data, error, mutate } = useReportWidgets(projectId, true);
  if (error && !data) return <CouldNotLoad title={t("pz-reports:widgets.could_not_load")} retry={mutate} />;
  if (!data)
    return (
      <Loader className="flex flex-col gap-2">
        <Loader.Item height="20px" />
        <Loader.Item height="20px" />
      </Loader>
    );
  if (data.length === 0) return <p className="text-body-xs-regular text-tertiary">{t("pz-reports:widgets.none")}</p>;
  const isFull = chosen.length >= MOST_CARDS;
  return (
    <div className="flex max-h-72 flex-col gap-4 overflow-y-auto rounded-md border border-subtle p-3">
      {data.map(({ name, widgets }) => (
        <fieldset key={widgets[0].id} className="flex min-w-0 flex-col gap-2">
          <legend dir="auto" className="mb-2 text-body-xs-medium text-secondary">
            {name}
          </legend>
          {widgets.map(({ id, title }) => (
            <CheckboxField
              key={id}
              size="md"
              label={title || t("pz-reports:widgets.untitled")}
              checked={chosen.includes(id)}
              disabled={isFull && !chosen.includes(id)}
              onCheckedChange={(isOn) => onChange(isOn ? [...chosen, id] : chosen.filter((each) => each !== id))}
            />
          ))}
        </fieldset>
      ))}
      {isFull && (
        <p className="text-body-xs-regular text-tertiary">{t("pz-reports:widgets.full", { most: MOST_CARDS })}</p>
      )}
    </div>
  );
}
