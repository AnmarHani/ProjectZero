// SPDX-License-Identifier: AGPL-3.0-only

const MAX_CODE_LENGTH = 6;

export type TUnitCodeState = {
  code: string;
  autoSync: boolean;
};

/** Keeps only uppercase ASCII letters and digits, up to 6 characters. */
export function sanitizeUnitCode(value: string): string {
  return value
    .replace(/[^A-Za-z0-9]/g, "")
    .toUpperCase()
    .slice(0, MAX_CODE_LENGTH);
}

/**
 * Derives an uppercase ASCII department code (max 6 chars) from an English name:
 * initials for multiple words, or up to 6 stripped alphanumerics for a single word.
 */
export function deriveUnitCode(name: string): string {
  const words = name.match(/[A-Za-z0-9]+/g) ?? [];
  if (words.length === 0) return "";
  if (words.length > 1) {
    const initials = words
      .map((word) => word[0])
      .join("")
      .toUpperCase()
      .slice(0, MAX_CODE_LENGTH);
    if (initials.length >= 2) return initials;
  }
  return sanitizeUnitCode(name);
}

/** Updates the department code from the English name while auto-sync is enabled. */
export function syncUnitCode(state: TUnitCodeState, nameEn: string): TUnitCodeState {
  if (!state.autoSync) return state;
  return { code: deriveUnitCode(nameEn), autoSync: true };
}

/** Applies a manual edit to the department code and disables auto-sync. */
export function editUnitCode(value: string): TUnitCodeState {
  return { code: sanitizeUnitCode(value), autoSync: false };
}
