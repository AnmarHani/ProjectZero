/**
 * Copyright (c) 2023-present Plane Software, Inc. and contributors
 * SPDX-License-Identifier: AGPL-3.0-only
 * See the LICENSE file for details.
 */

import { observer } from "mobx-react";
import {
  MenuRadioGroup,
  MenuRadioItem,
  MenuSubmenu,
  MenuSubmenuContent,
  MenuSubmenuTrigger,
} from "@makeplane/propel/components/menu";
import { useTranslation } from "@plane/i18n";
import type { IIssueDisplayFilterOptions, TIssueGroupByOptions } from "@plane/types";
// helpers
import { useGroupByOptions } from "../../../utils";
// local imports
import { DisplayFilterCurrentValue } from "./current-value";
import {
  ProjectZeroDueDateChoice,
  ProjectZeroFieldChoiceName,
  ProjectZeroFieldChoices,
} from "@/projectzero/components/field-groups/display-options"; // PROJECTZERO-PATCH(WG1) PROJECTZERO-PATCH(WG2)

type Props = {
  displayFilters: IIssueDisplayFilterOptions | undefined;
  groupByOptions: TIssueGroupByOptions[];
  handleUpdate: (val: TIssueGroupByOptions) => void;
  ignoreGroupedFilters: Partial<TIssueGroupByOptions>[];
};

export const FilterGroupBy = observer(function FilterGroupBy(props: Props) {
  const { displayFilters, groupByOptions, handleUpdate, ignoreGroupedFilters } = props;
  // hooks
  const { t } = useTranslation();

  const selectedGroupBy = displayFilters?.group_by ?? null;
  const selectedSubGroupBy = displayFilters?.sub_group_by ?? null;

  const options = useGroupByOptions(groupByOptions).filter((groupBy) => {
    // a board or list can't group and sub-group by the same property
    // PROJECTZERO-PATCH(WG2) begin
    if (
      (displayFilters?.layout === "kanban" || displayFilters?.layout === "list") &&
      selectedSubGroupBy !== null &&
      groupBy.key === selectedSubGroupBy
    )
      return false;
    // PROJECTZERO-PATCH(WG2) end
    return !ignoreGroupedFilters.includes(groupBy?.key);
  });
  const selectedOption = options.find((option) => option.key === selectedGroupBy);

  return (
    <MenuSubmenu>
      <MenuSubmenuTrigger
        label={t("common.group_by")}
        trailing={
          selectedOption ? (
            <DisplayFilterCurrentValue>{t(selectedOption.titleTranslationKey)}</DisplayFilterCurrentValue>
          ) : (
            <ProjectZeroFieldChoiceName value={selectedGroupBy} /> // PROJECTZERO-PATCH(WG1): or the custom field
          )
        }
      />
      <MenuSubmenuContent>
        <MenuRadioGroup value={selectedGroupBy} onValueChange={(value: TIssueGroupByOptions) => handleUpdate(value)}>
          {options.map((groupBy) => (
            <MenuRadioItem key={groupBy.key ?? "none"} value={groupBy.key} label={t(groupBy.titleTranslationKey)} />
          ))}
        </MenuRadioGroup>
        {/* PROJECTZERO-PATCH(WG2) begin */}
        {groupByOptions.length > 0 && (
          <ProjectZeroDueDateChoice
            value={selectedGroupBy}
            onChange={(key) => handleUpdate(key as TIssueGroupByOptions)}
          />
        )}
        {/* PROJECTZERO-PATCH(WG2) end */}
        {/* PROJECTZERO-PATCH(WG1) begin */}
        {groupByOptions.length > 0 && (
          <ProjectZeroFieldChoices
            use="group"
            value={selectedGroupBy}
            onChange={(key) => handleUpdate(key as TIssueGroupByOptions)}
            except={
              displayFilters?.layout === "kanban" || displayFilters?.layout === "list" ? selectedSubGroupBy : null // PROJECTZERO-PATCH(WG2)
            }
          />
        )}
        {/* PROJECTZERO-PATCH(WG1) end */}
      </MenuSubmenuContent>
    </MenuSubmenu>
  );
});
