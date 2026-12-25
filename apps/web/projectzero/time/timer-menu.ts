/**
 * Copyright (c) 2023-present Plane Software, Inc. and contributors
 * SPDX-License-Identifier: AGPL-3.0-only
 * See the LICENSE file for details.
 */

export type TTimerMenu = "closed" | "preview" | "pinned";

/** A click pins the preview even after the user has spent time reading it.
 * A pending pointer-leave event must not dismiss a pinned menu. */
export function timerMenuAfter(mode: TTimerMenu, reason: string, open: boolean): TTimerMenu {
  if (reason === "trigger-press") return mode === "pinned" ? "closed" : "pinned";
  if (reason === "trigger-hover" && mode === "pinned") return mode;
  return open ? "preview" : "closed";
}
