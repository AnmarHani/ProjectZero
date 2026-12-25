/**
 * Copyright (c) 2023-present Plane Software, Inc. and contributors
 * SPDX-License-Identifier: AGPL-3.0-only
 * See the LICENSE file for details.
 */

import type { TLogoProps } from "./common";

// PROJECTZERO-PATCH(W35) begin
/** Where a sticky floats over every page. `x` and `y` are shares of the free space of the window, the size is in
 * pixels, and the highest `order` is on top. */
export type TStickyPin = {
  x: number;
  y: number;
  width: number;
  height: number;
  order: number;
  folded: boolean;
};
// PROJECTZERO-PATCH(W35) end

export type TSticky = {
  created_at?: string | undefined;
  created_by?: string | undefined;
  background_color?: string | null | undefined;
  description?: object | undefined;
  description_html?: string | undefined;
  id: string;
  logo_props: TLogoProps | undefined;
  name?: string;
  pin?: TStickyPin | null; // PROJECTZERO-PATCH(W35)
  sort_order: number | undefined;
  updated_at?: string | undefined;
  updated_by?: string | undefined;
  workspace: string | undefined;
};
