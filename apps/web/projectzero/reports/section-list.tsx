// SPDX-License-Identifier: AGPL-3.0-only

import { useId } from "react";
import type { ReactNode } from "react";
import { reorderWithEdge } from "@atlaskit/pragmatic-drag-and-drop-hitbox/util/reorder-with-edge";
import { CheckboxField } from "@makeplane/propel/components/checkbox-field";
import { useTranslation } from "@plane/i18n";
import { GripRow } from "@/projectzero/components/grip-row";
import { swap } from "@/projectzero/components/request-types/builder/form-edit";
import { MoveMenu } from "@/projectzero/components/request-types/builder/move-menu";
import type { TReportOptions, TReportSection } from "@/projectzero/services/reports.service";
import { inOrder, toggled } from "./options";

type Props = {
  options: TReportOptions;
  /** Those that this person or this project cannot have. */
  without: readonly TReportSection[];
  onChange: (sections: TReportSection[]) => void;
  /** What belongs to a section that is in the report. */
  details: Partial<Record<TReportSection, ReactNode>>;
};

/** What stands in the report, in its order. Whatever a section still needs is asked for under its name. */
export function SectionList({ options, without, onChange, details }: Props) {
  const { t } = useTranslation();
  const listId = useId();
  const chosen = options.sections.filter((section) => !without.includes(section));
  const shown = inOrder(options).filter((section) => !without.includes(section));

  const row = (section: TReportSection, index: number) => {
    const isIn = chosen.includes(section);
    const name = t(`pz-reports:section.${section}.name`);
    const up = isIn ? swap(chosen, index, -1) : null;
    const down = isIn ? swap(chosen, index, 1) : null;
    const line = (
      <div className="flex min-w-0 flex-1 items-start gap-2 py-1">
        <div className="min-w-0 flex-1">
          <CheckboxField
            size="md"
            label={name}
            description={t(`pz-reports:section.${section}.about`)}
            checked={isIn}
            onCheckedChange={() => onChange(toggled({ kind: options.kind, sections: chosen }, section))}
          />
        </div>
        {isIn && chosen.length > 1 && (
          <MoveMenu
            label={t("pz-reports:section.move", { name })}
            onUp={up && (() => onChange(up))}
            onDown={down && (() => onChange(down))}
          />
        )}
      </div>
    );
    return (
      <li key={section} className="flex flex-col">
        {isIn ? (
          <GripRow
            listId={listId}
            index={index}
            onDrop={(startIndex, closestEdgeOfTarget) =>
              onChange(
                reorderWithEdge({
                  list: chosen,
                  startIndex,
                  indexOfTarget: index,
                  closestEdgeOfTarget,
                  axis: "vertical",
                })
              )
            }
          >
            {line}
          </GripRow>
        ) : (
          // As far in as the rows with a grip.
          <div className="flex ps-5">{line}</div>
        )}
        {isIn && details[section] && <div className="flex flex-col gap-3 ps-12 pt-1 pb-3">{details[section]}</div>}
      </li>
    );
  };

  return <ul className="flex flex-col">{shown.map(row)}</ul>;
}
