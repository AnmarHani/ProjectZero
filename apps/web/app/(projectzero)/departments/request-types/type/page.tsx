// SPDX-License-Identifier: AGPL-3.0-only

import { RequestTypeBuilder } from "@/projectzero/components/request-types/builder/root";
import type { Route } from "./+types/page";

export default function RequestTypePage({ params }: Route.ComponentProps) {
  return <RequestTypeBuilder key={params.typeId} {...params} />;
}
