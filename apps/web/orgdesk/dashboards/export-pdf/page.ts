// SPDX-License-Identifier: AGPL-3.0-only

export const PAGE_SIZES = ["A4", "LETTER"] as const;
export const ORIENTATIONS = ["landscape", "portrait"] as const;
export type TPageSize = (typeof PAGE_SIZES)[number];
export type TOrientation = (typeof ORIENTATIONS)[number];
export type TPdfPage = { size: TPageSize; orientation: TOrientation };

export const DEFAULT_PAGE: TPdfPage = { size: "A4", orientation: "landscape" };

// Characters that Windows or macOS do not take in a file name, besides the invisible ones.
const NOT_IN_A_FILE_NAME = new Set('\\/:*?"<>|');
const isAllowed = (character: string) => !NOT_IN_A_FILE_NAME.has(character) && character.charCodeAt(0) >= 32;

/** "{dashboard} {date}.pdf", with the day of the person's own clock. */
export const fileName = (name: string, day: Date) => {
  const date = [day.getFullYear(), day.getMonth() + 1, day.getDate()]
    .map((part) => String(part).padStart(2, "0"))
    .join("-");
  const safe = Array.from(name, (character) => (isAllowed(character) ? character : " "))
    .join("")
    .replace(/\s+/g, " ")
    .trim();
  return `${safe ? `${safe} ` : ""}${date}.pdf`;
};

/** What the browser remembers, or the default for anything it does not know. */
export const knownPage = (stored: Partial<TPdfPage> | null | undefined): TPdfPage => ({
  size: PAGE_SIZES.find((size) => size === stored?.size) ?? DEFAULT_PAGE.size,
  orientation: ORIENTATIONS.find((orientation) => orientation === stored?.orientation) ?? DEFAULT_PAGE.orientation,
});
