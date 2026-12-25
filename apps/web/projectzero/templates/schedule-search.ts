// Copyright (c) 2023-present Plane Software, Inc. and contributors
// SPDX-License-Identifier: AGPL-3.0-only
// See the LICENSE file for details.

const normalize = (text: string) => text.normalize("NFKD").replace(/\p{M}/gu, "").toLowerCase();

/** Match only names already returned by the reader's schedule endpoint. */
export function matchesSchedule(label: string | null, query: string) {
  return normalize(label ?? "").includes(normalize(query.trim()));
}
