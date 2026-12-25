// Copyright (c) 2023-present Plane Software, Inc. and contributors
// SPDX-License-Identifier: AGPL-3.0-only
// See the LICENSE file for details.

import type { TRequestDetail } from "../types";

/** The server evaluates both who may rate and the edit window in its clock. */
export function ratingMode({ rating, actions }: Pick<TRequestDetail["pz"], "rating" | "actions">) {
  const mayRate = actions.includes("rate");
  if (!rating) return mayRate ? "new" : "hidden";
  return mayRate ? "change" : "read";
}

export function ratingCacheKey(candidate: unknown, userId: string | undefined, id: string, number: string): boolean {
  if (!userId || !Array.isArray(candidate)) return false;
  const [kind, user, ref] = candidate;
  return kind === "pz-request" && user === userId && (ref === id.toUpperCase() || ref === number.toUpperCase());
}
