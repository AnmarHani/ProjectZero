// SPDX-License-Identifier: AGPL-3.0-only

/** Plane's texts name their product about a hundred times. The organization gives it its own name. */
export const withProductName = (text: string, productName: string): string =>
  text.replace(/\bPlane\b/g, () => productName);
