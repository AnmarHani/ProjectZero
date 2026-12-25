// Copyright (c) 2023-present Plane Software, Inc. and contributors
// SPDX-License-Identifier: AGPL-3.0-only
// See the LICENSE file for details.

import { TakeJoin } from "@/projectzero/team-work/take-join";

export function TakeButton({ id, number }: { id: string; number: string }) {
  return <TakeJoin target={{ kind: "request", id }} number={number} can={["take"]} />;
}
