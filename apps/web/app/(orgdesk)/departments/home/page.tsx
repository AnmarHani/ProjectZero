// SPDX-License-Identifier: AGPL-3.0-only

import { DepartmentHome } from "@/orgdesk/departments/home/home-page";
import type { Route } from "./+types/page";

export default function DepartmentHomePage({ params: { code } }: Route.ComponentProps) {
  return <DepartmentHome code={code} />;
}
