/**
 * Copyright (c) 2023-present Plane Software, Inc. and contributors
 * SPDX-License-Identifier: AGPL-3.0-only
 * See the LICENSE file for details.
 */

import type { AnalyticsTab } from "@plane/types";
import { Overview } from "@/components/analytics/overview";
import { WorkItems } from "@/components/analytics/work-items";
import { Workload } from "@/projectzero/workload/workload"; // PROJECTZERO-PATCH(W83)

export const getAnalyticsTabs = (t: (key: string, params?: Record<string, any>) => string): AnalyticsTab[] => [
  { key: "overview", label: t("common.overview"), content: Overview, isDisabled: false },
  { key: "work-items", label: t("sidebar.work_items"), content: WorkItems, isDisabled: false },
  // PROJECTZERO-PATCH(W83) begin
  {
    key: "workload" as AnalyticsTab["key"],
    label: t("pz-workload:title"),
    content: () => <Workload />,
    isDisabled: false,
  },
  // PROJECTZERO-PATCH(W83) end
];
