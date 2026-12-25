// SPDX-License-Identifier: AGPL-3.0-only

import type { CSSProperties } from "react";

export type TGround = "light" | "dark";

const WHITE = "oklch(1 0 0)";

/**
 * The neutral colours of one theme for a box on a page that may be in the other. Propel gives a theme's colours to the
 * page as a whole, so the ones such a box uses are written out here, with the values of its variables.css.
 */
export const GROUNDS: Record<TGround, CSSProperties> = {
  light: {
    "--bg-canvas": "oklch(0.9614 0.0013 286.38)",
    "--bg-surface-1": WHITE,
    "--bg-layer-2": WHITE,
    "--bg-layer-3": "oklch(0.9614 0.0013 286.38)",
    "--border-subtle": "oklch(0.9396 0.0017 247.84)",
    "--txt-primary": "oklch(0.1689 0.0021 286.18)",
    "--txt-secondary": "oklch(0.3225 0.0045 219.62)",
    "--txt-on-color": WHITE,
    "--txt-inverse": WHITE,
  } as CSSProperties,
  dark: {
    "--bg-canvas": "oklch(0.1689 0.0021 286.18)",
    "--bg-surface-1": "oklch(0.1917 0.002 286.21)",
    "--bg-layer-2": "oklch(0.2378 0.0029 230.83)",
    "--bg-layer-3": "oklch(0.2593 0.0033 230.84)",
    "--border-subtle": "oklch(0.2593 0.0033 230.84)",
    "--txt-primary": "oklch(0.9235 0.0017 230.69)",
    "--txt-secondary": "oklch(0.8455 0.0035 230.72)",
    "--txt-on-color": "oklch(0.9851 0 0)",
    "--txt-inverse": "oklch(0.9851 0 0)",
  } as CSSProperties,
};
