// Copyright (c) 2023-present Plane Software, Inc. and contributors
// SPDX-License-Identifier: AGPL-3.0-only
// See the LICENSE file for details.

import { useParams } from "next/navigation";
import { EIssuesStoreType, STATIC_VIEW_TYPES } from "@plane/types";
import { useGlobalView } from "@/hooks/store/use-global-view";
import { useProjectView } from "@/hooks/store/use-project-view";
import { useIssueStoreType } from "@/hooks/use-issue-layout-store";
import { allowedControls } from "./controls";

/** Apply the same choices inside a layout as in the page header, including while its settings load. */
export function useReaderControls() {
  const { viewId, globalViewId } = useParams();
  const store = useIssueStoreType();
  const { getViewById } = useProjectView();
  const { getViewDetailsById } = useGlobalView();
  if (store === EIssuesStoreType.PROJECT_VIEW && viewId)
    return allowedControls(getViewById(viewId.toString()) ?? { display_filters: {} });
  if (store === EIssuesStoreType.GLOBAL && globalViewId && !STATIC_VIEW_TYPES.includes(globalViewId.toString()))
    return allowedControls(getViewDetailsById(globalViewId.toString()) ?? { display_filters: {} });
  return allowedControls();
}
