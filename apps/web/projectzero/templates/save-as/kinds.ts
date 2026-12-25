// Copyright (c) 2023-present Plane Software, Inc. and contributors
// SPDX-License-Identifier: AGPL-3.0-only
// See the LICENSE file for details.

import type { TTemplateKind } from "@/projectzero/services/template.service";
import type { TSaveSource } from "../save-as.store";

// Cycle and project templates already have their own editor tabs.
export const SAVE_AS_KINDS: readonly TTemplateKind[] = ["work_item", "cycle", "project"];
const NEEDS = { work_item: "project.items.write", cycle: "project.items.write", project: "project.manage" } as const;

export function maySave(source: TSaveSource, can: (permission: string, place: { project: string }) => boolean) {
  return (
    !!source.id &&
    !!source.projectId &&
    SAVE_AS_KINDS.includes(source.kind) &&
    can(NEEDS[source.kind], { project: source.projectId })
  );
}
