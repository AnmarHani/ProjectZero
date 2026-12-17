/**
 * Copyright (c) 2023-present Plane Software, Inc. and contributors
 * SPDX-License-Identifier: AGPL-3.0-only
 * See the LICENSE file for details.
 */

import type { RouteConfigEntry } from "@react-router/dev/routes";
// ORGDESK-PATCH(W1) begin
import { orgdeskRoutes } from "../(orgdesk)/routes";

export const extendedRoutes: RouteConfigEntry[] = [...orgdeskRoutes];
// ORGDESK-PATCH(W1) end
