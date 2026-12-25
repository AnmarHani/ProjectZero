/**
 * Copyright (c) 2023-present Plane Software, Inc. and contributors
 * SPDX-License-Identifier: AGPL-3.0-only
 * See the LICENSE file for details.
 */

import { DocsDirectory } from "@/projectzero/docs/page";
import type { Route } from "./+types/page";

export default function DocsPage({ params }: Route.ComponentProps) {
  return <DocsDirectory workspaceSlug={params.workspaceSlug} />;
}
