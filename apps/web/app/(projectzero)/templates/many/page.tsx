// Copyright (c) 2023-present Plane Software, Inc. and contributors
// SPDX-License-Identifier: AGPL-3.0-only
// See the LICENSE file for details.

import { ManyPage } from "@/projectzero/templates/many/page-root";
import type { Route } from "./+types/page";
export default function ManyRoute({ params }: Route.ComponentProps) {
  return <ManyPage key={params.templateId} id={params.templateId} />;
}
