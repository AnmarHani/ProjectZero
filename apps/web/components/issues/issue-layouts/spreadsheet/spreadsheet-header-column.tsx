/**
 * Copyright (c) 2023-present Plane Software, Inc. and contributors
 * SPDX-License-Identifier: AGPL-3.0-only
 * See the LICENSE file for details.
 */

import { useRef } from "react";
//types
import { observer } from "mobx-react";
import type { IIssueDisplayFilterOptions, IIssueDisplayProperties } from "@plane/types";
//components
import { SPREADSHEET_PROPERTY_DETAILS } from "@plane/constants"; // PROJECTZERO-PATCH(W42)
import { useTranslation } from "@plane/i18n"; // PROJECTZERO-PATCH(W42)
import { shouldRenderColumn } from "@/helpers/issue-filter.helper";
import { WithDisplayPropertiesHOC } from "../properties/with-display-properties-HOC";
import { HeaderColumn } from "./columns/header-column";

interface Props {
  displayProperties: IIssueDisplayProperties;
  property: keyof IIssueDisplayProperties;
  isEstimateEnabled: boolean;
  displayFilters: IIssueDisplayFilterOptions;
  // PROJECTZERO-PATCH(W42)
  handleDisplayFilterUpdate?: (data: Partial<IIssueDisplayFilterOptions>) => void;
  isEpic?: boolean;
}
export const SpreadsheetHeaderColumn = observer(function SpreadsheetHeaderColumn(props: Props) {
  const { displayProperties, displayFilters, property, handleDisplayFilterUpdate, isEpic = false } = props;

  //hooks
  const tableHeaderCellRef = useRef<HTMLTableCellElement | null>(null);

  const { t } = useTranslation(); // PROJECTZERO-PATCH(W42)
  const shouldRenderProperty = shouldRenderColumn(property);

  return (
    <WithDisplayPropertiesHOC
      displayProperties={displayProperties}
      displayPropertyKey={property}
      shouldRenderProperty={() => shouldRenderProperty}
    >
      <th
        className="h-11 min-w-36 items-center border-r-[0.5px] border-b-[0.5px] border-subtle bg-layer-1 py-1 text-body-xs-medium nth-last-2:border-r-0"
        ref={tableHeaderCellRef}
        tabIndex={handleDisplayFilterUpdate ? 0 : undefined} // PROJECTZERO-PATCH(W42)
      >
        {/* PROJECTZERO-PATCH(W42) begin */}
        {handleDisplayFilterUpdate ? (
          <HeaderColumn
            displayFilters={displayFilters}
            handleDisplayFilterUpdate={handleDisplayFilterUpdate}
            property={property}
            onClose={() => {
              tableHeaderCellRef?.current?.focus();
            }}
            isEpic={isEpic}
          />
        ) : (
          <span className="px-2 text-secondary">
            {t(SPREADSHEET_PROPERTY_DETAILS[property]?.i18n_title ?? "common.untitled")}
          </span>
        )}
        {/* PROJECTZERO-PATCH(W42) end */}
      </th>
    </WithDisplayPropertiesHOC>
  );
});
