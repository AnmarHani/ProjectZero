// SPDX-License-Identifier: AGPL-3.0-only

import { ApiReference } from "@/projectzero/api-reference/api-reference";
import type { Route } from "./+types/page";

export default function ApiReferencePage({ params: { operationId } }: Route.ComponentProps) {
  return <ApiReference operationId={operationId} />;
}
