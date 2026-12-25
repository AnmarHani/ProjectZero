/**
 * Copyright (c) 2023-present Plane Software, Inc. and contributors
 * SPDX-License-Identifier: AGPL-3.0-only
 * See the LICENSE file for details.
 */

import React from "react";
import { observer } from "mobx-react";
// plane imports
import type { IIssueLabel } from "@plane/types";
import { labelSearchText } from "@/projectzero/i18n/state-name"; // PROJECTZERO-PATCH(W20)
// local imports
import { PowerKMenuBuilder } from "./builder";

type Props = {
  labels: IIssueLabel[];
  onSelect: (label: IIssueLabel) => void;
  value?: string[];
};

export const PowerKLabelsMenu = observer(function PowerKLabelsMenu({ labels, onSelect, value }: Props) {
  return (
    <PowerKMenuBuilder
      items={labels}
      getIconNode={(label) => (
        <span className="grid size-3.5 shrink-0 place-items-center">
          <span className="size-2.5 rounded-full" style={{ backgroundColor: label.color }} />
        </span>
      )}
      getKey={(label) => label.id}
      getValue={labelSearchText} // PROJECTZERO-PATCH(W20)
      getLabel={(label) => label.name}
      isSelected={(label) => !!value?.includes(label.id)}
      onSelect={onSelect}
      emptyText="pz-shell:command_menu.no_labels" // PROJECTZERO-PATCH(W20)
    />
  );
});
