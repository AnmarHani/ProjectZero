// SPDX-License-Identifier: AGPL-3.0-only

import { getContrastRatio, hexToRgb } from "@plane/utils";

/** The main colour until an org admin chooses one. The server starts with the same. */
export const DEFAULT_COLOUR = "#0B6B6B";
export const WHITE = "#FFFFFF";
const INK = "#0F0F10";

/** White or near black, whichever reads better on the colour. One of the two always can be read. */
export function readableInk(colour: string): string {
  const contrast = (ink: string) => getContrastRatio(hexToRgb(ink), hexToRgb(colour));
  return contrast(WHITE) >= contrast(INK) ? WHITE : INK;
}
