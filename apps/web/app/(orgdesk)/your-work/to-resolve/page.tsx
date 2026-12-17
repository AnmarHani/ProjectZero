// SPDX-License-Identifier: AGPL-3.0-only

import { Navigate } from "react-router";
import type { Route } from "./+types/page";

// Nobody has this tab yet (TK-120).
export default function ToResolvePage({ params: { workspaceSlug, userId } }: Route.ComponentProps) {
  return <Navigate to={`/${workspaceSlug}/profile/${userId}/`} replace />;
}
