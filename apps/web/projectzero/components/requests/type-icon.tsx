// SPDX-License-Identifier: AGPL-3.0-only

import { Logo } from "@plane/blocks/emoji-icon-picker";
import type { TRequestRow } from "./types";

/** The icon of a request type beside its name. Some icons are drawn by a word, which nobody should hear. */
export function RequestTypeIcon({ type, size }: { type: TRequestRow["pz"]["type"]; size: number }) {
  return (
    <span aria-hidden="true" className="inline-flex shrink-0">
      <Logo logo={type.icon} size={size} />
    </span>
  );
}
