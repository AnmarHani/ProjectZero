// Copyright (c) 2023-present Plane Software, Inc. and contributors
// SPDX-License-Identifier: AGPL-3.0-only
// See the LICENSE file for details.

import { Automations } from "@/projectzero/automations/page";
import type { Route } from "./+types/page";

export default function AutomationsPage({ params }: Route.ComponentProps) {
  return <Automations workspaceSlug={params.workspaceSlug} />;
}
