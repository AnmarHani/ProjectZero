// SPDX-License-Identifier: AGPL-3.0-only

import { HelpCenter } from "@/projectzero/help/help-center";
import type { Route } from "./+types/page";

export default function HelpPage({ params: { workspaceSlug } }: Route.ComponentProps) {
  return <HelpCenter slug={workspaceSlug} />;
}
