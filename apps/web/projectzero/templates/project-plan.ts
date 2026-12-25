// Copyright (c) 2023-present Plane Software, Inc. and contributors
// SPDX-License-Identifier: AGPL-3.0-only
// See the LICENSE file for details.

import type { TPlan } from "@/projectzero/services/template.service";

type Person = TPlan["adds_members"][number];

/** A project lead joins as a manager. The creator may be the lead without appearing among the additions. */
export function projectPlanPeople(plan: Pick<TPlan, "project" | "adds_members">, creator?: Person | null) {
  const leadId = plan.project?.lead;
  const lead = leadId
    ? leadId === creator?.id
      ? creator.display_name
      : plan.adds_members.find((person) => person.id === leadId)?.display_name
    : undefined;
  return { lead, editors: plan.adds_members.filter((person) => person.id !== leadId) };
}
