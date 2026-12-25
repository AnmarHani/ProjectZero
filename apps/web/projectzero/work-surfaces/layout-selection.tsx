// Copyright (c) 2023-present Plane Software, Inc. and contributors
// SPDX-License-Identifier: AGPL-3.0-only
// See the LICENSE file for details.

import { ISSUE_LAYOUTS } from "@plane/constants";
import type { EIssueLayoutTypes } from "@plane/types";
import { LayoutSelection, MobileLayoutSelection } from "@/components/issues/issue-layouts/filters";

const layouts = ISSUE_LAYOUTS.map(({ key }) => key);

export function WorkLayoutSelection({
  activeLayout,
  onChange,
}: {
  activeLayout?: EIssueLayoutTypes;
  onChange: (layout: EIssueLayoutTypes) => void;
}) {
  return (
    <>
      <div className="hidden md:block">
        <LayoutSelection layouts={layouts} selectedLayout={activeLayout} onChange={onChange} />
      </div>
      <div className="md:hidden">
        <MobileLayoutSelection layouts={layouts} activeLayout={activeLayout} onChange={onChange} />
      </div>
    </>
  );
}
