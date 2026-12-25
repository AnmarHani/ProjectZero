// Copyright (c) 2023-present Plane Software, Inc. and contributors
// SPDX-License-Identifier: AGPL-3.0-only
// See the LICENSE file for details.

import { DepartmentRequests } from "@/projectzero/departments/requests/page";
import type { Route } from "./+types/page";

export default function DepartmentRequestsPage({ params: { code } }: Route.ComponentProps) {
  return <DepartmentRequests code={code} />;
}
