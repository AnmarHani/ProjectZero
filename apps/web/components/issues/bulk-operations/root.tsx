/**
 * Copyright (c) 2023-present Plane Software, Inc. and contributors
 * SPDX-License-Identifier: AGPL-3.0-only
 * See the LICENSE file for details.
 */

// PROJECTZERO-PATCH(W19) begin
import type { TSelectionHelper } from "@/hooks/use-multiple-select";

type Props = {
  className?: string;
  selectionHelpers: TSelectionHelper;
};

/** Plane shows an upgrade banner here. Our bulk actions take its place. */
export function IssueBulkOperationsRoot(_props: Props) {
  return null;
}
// PROJECTZERO-PATCH(W19) end
