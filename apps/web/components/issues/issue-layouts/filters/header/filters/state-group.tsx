/**
 * Copyright (c) 2023-present Plane Software, Inc. and contributors
 * SPDX-License-Identifier: AGPL-3.0-only
 * See the LICENSE file for details.
 */

import { observer } from "mobx-react";
import { StateGroupIcon } from "@plane/blocks/icons";
import { useTranslation } from "@plane/i18n"; // PROJECTZERO-PATCH(WS1)
import { visibleStateGroups } from "@plane/utils"; // PROJECTZERO-PATCH(WS1)
// components
import { FilterSubmenu } from "@/components/common/filters/filter-submenu";

type Props = {
  appliedFilters: string[] | null;
  handleUpdate: (val: string) => void;
  includeBlocked: boolean; // PROJECTZERO-PATCH(WS1)
};

export const FilterStateGroup = observer(function FilterStateGroup(props: Props) {
  // PROJECTZERO-PATCH(WS1) begin
  const { appliedFilters, handleUpdate, includeBlocked } = props;
  const { t } = useTranslation();
  const options = visibleStateGroups(includeBlocked || !!appliedFilters?.includes("blocked")).map(({ key }) => ({
    value: key,
    label: t(`pz-filters:state_group.${key}`),
    icon: <StateGroupIcon stateGroup={key} />,
  }));
  // PROJECTZERO-PATCH(WS1) end

  return (
    <FilterSubmenu
      label={t("common.state_group")} // PROJECTZERO-PATCH(WS1)
      options={options} // PROJECTZERO-PATCH(WS1)
      appliedFilters={appliedFilters}
      onToggle={handleUpdate}
    />
  );
});
