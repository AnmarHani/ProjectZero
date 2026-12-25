// Copyright (c) 2023-present Plane Software, Inc. and contributors
// SPDX-License-Identifier: AGPL-3.0-only
// See the LICENSE file for details.

import { MeetingsPage } from "@/projectzero/calendar/page";
import type { Route } from "./+types/page";

export default function Meetings({ params }: Route.ComponentProps) {
  return <MeetingsPage workspaceSlug={params.workspaceSlug} />;
}
