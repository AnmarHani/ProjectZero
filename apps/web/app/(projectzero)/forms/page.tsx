// SPDX-License-Identifier: AGPL-3.0-only

import { FormsPage } from "@/projectzero/forms/library";
import type { Route } from "./+types/page";

export default function FormsListPage({ params }: Route.ComponentProps) {
  return <FormsPage workspaceSlug={params.workspaceSlug} />;
}
