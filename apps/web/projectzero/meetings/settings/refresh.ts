// Copyright (c) 2023-present Plane Software, Inc. and contributors
// SPDX-License-Identifier: AGPL-3.0-only
// See the LICENSE file for details.

export const nextReadState = (previous: string | undefined, current: string | undefined, elapsed: number) => {
  if (current && previous !== current) return "complete";
  return elapsed >= 60_000 ? "delayed" : "waiting";
};
