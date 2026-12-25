/**
 * Copyright (c) 2023-present Plane Software, Inc. and contributors
 * SPDX-License-Identifier: AGPL-3.0-only
 * See the LICENSE file for details.
 */

import { observer } from "mobx-react";

// icons
import { EIconSize, STATE_GROUPS } from "@plane/constants"; // PROJECTZERO-PATCH(WS1)
import { StateGroupIcon } from "@plane/blocks/icons";
import { useTranslation } from "@plane/i18n"; // PROJECTZERO-PATCH(WS1)
import type { TStateGroups } from "@plane/types";
import { RemovableChip } from "@/components/common/removable-chip";

type Props = {
  handleRemove: (val: string) => void;
  values: string[];
};

export const AppliedStateGroupFilters = observer(function AppliedStateGroupFilters(props: Props) {
  const { handleRemove, values } = props;
  const { t } = useTranslation(); // PROJECTZERO-PATCH(WS1)

  return (
    <>
      {/* PROJECTZERO-PATCH(WS1) begin */}
      {values.map((stateGroup) => {
        const label = Object.hasOwn(STATE_GROUPS, stateGroup) ? t(`pz-filters:state_group.${stateGroup}`) : stateGroup;
        return (
          <RemovableChip
            key={stateGroup}
            variant="soft"
            icon={<StateGroupIcon stateGroup={stateGroup as TStateGroups} size={EIconSize.SM} />}
            label={label}
            ariaLabel={label}
            onRemove={() => handleRemove(stateGroup)}
          />
        );
      })}
      {/* PROJECTZERO-PATCH(WS1) end */}
    </>
  );
});
