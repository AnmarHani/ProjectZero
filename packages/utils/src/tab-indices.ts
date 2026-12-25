/**
 * Copyright (c) 2023-present Plane Software, Inc. and contributors
 * SPDX-License-Identifier: AGPL-3.0-only
 * See the LICENSE file for details.
 */

// plane imports
import { ETabIndices, TAB_INDEX_MAP } from "@plane/constants"; // PROJECTZERO-PATCH(W5)

export const getTabIndex = (type?: ETabIndices, isMobile: boolean = false) => {
  // PROJECTZERO-PATCH(W5): Follow the work item's DOM order, including field and AI controls added at runtime.
  const getIndex = (key: string) =>
    isMobile || type === ETabIndices.ISSUE_FORM || type === ETabIndices.PROJECT_CREATE // PROJECTZERO-PATCH(WT4)
      ? undefined
      : type && TAB_INDEX_MAP[type].findIndex((tabIndex) => tabIndex === key) + 1;

  const baseTabIndex = isMobile ? -1 : 1;

  return { getIndex, baseTabIndex };
};
