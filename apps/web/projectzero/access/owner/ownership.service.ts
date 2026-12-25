// Copyright (c) 2023-present Plane Software, Inc. and contributors
// SPDX-License-Identifier: AGPL-3.0-only
// See the LICENSE file for details.

import { PzApiService } from "@/projectzero/services/pz-api.service";
import type { TMemberRow } from "@/projectzero/services/people.service";
import type { TTransfer } from "./rules";

type TReceipt = { owner_id: string; previous_owner_id: string };

class OwnershipService extends PzApiService {
  /** Leave inactive accounts out of the picker at source. */
  active = (slug: string) => this.call<TMemberRow[]>("get", `/api/workspaces/${slug}/members/`);
  transfer = (body: TTransfer) => this.call<TReceipt>("post", "/org/owner/transfer/", body);
}

export const ownershipService = new OwnershipService();
