// SPDX-License-Identifier: AGPL-3.0-only

import { RepeatingWork } from "@/projectzero/templates/repeat/page";
import type { Route } from "./+types/page";

export default function RepeatingWorkPage({ params }: Route.ComponentProps) {
  return <RepeatingWork workspaceSlug={params.workspaceSlug} />;
}
