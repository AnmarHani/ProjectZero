// Copyright (c) 2023-present Plane Software, Inc. and contributors
// SPDX-License-Identifier: AGPL-3.0-only
// See the LICENSE file for details.

import type { TDepartmentSettings } from "../services/unit.service";

export type TTab = "general" | "folders" | "working-days" | "statuses" | "labels";

export function departmentTabs(can: TDepartmentSettings["can"], manager: boolean, structure: boolean) {
  const tabs: TTab[] = [];
  if (manager || can.includes("rename") || can.includes("members")) tabs.push("general");
  if (can.includes("folders")) tabs.push("folders");
  if (manager) tabs.push("working-days");
  if (structure) tabs.push("statuses", "labels");
  return tabs;
}
