// SPDX-License-Identifier: AGPL-3.0-only

import { createContext, useContext } from "react";
import type { TSide } from "./fill";

/**
 * Whether the Translate button filled in a text and nobody has changed it since. A form whose fields sit deep below
 * its button, like the request type builder, hands this down instead of passing it through every part.
 */
export const FillMarks = createContext<(key: string, side: TSide) => boolean>(() => false);

export const useFillMark = (key: string | undefined, side: TSide) => {
  const isProposed = useContext(FillMarks);
  return key !== undefined && isProposed(key, side);
};
