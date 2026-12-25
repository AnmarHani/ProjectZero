// SPDX-License-Identifier: AGPL-3.0-only

import { SetupGuide } from "@/projectzero/setup/guide/guide";
import type { Route } from "./+types/page";

/** The setup guide, for who runs the organization. */
export default function SetupPage({ params: { workspaceSlug } }: Route.ComponentProps) {
  return <SetupGuide slug={workspaceSlug} />;
}
