// SPDX-License-Identifier: AGPL-3.0-only

import { fileName } from "./export-pdf/page";

/** "{card} {date}.csv", using the same safe character rules as PDF export. */
export const csvFileName = (title: string, day: Date = new Date()): string =>
  fileName(title, day).replace(/\.pdf$/, ".csv");

/** Reads a filename from a `Content-Disposition` header, preferring RFC 5987 `filename*`. */
export function filenameFromDisposition(header: string | undefined): string | undefined {
  if (!header) return undefined;
  const encoded = /filename\*\s*=\s*UTF-8''([^;\r\n]+)/i.exec(header)?.[1];
  if (encoded) {
    try {
      const decoded = decodeURIComponent(encoded.trim());
      if (decoded) return decoded;
    } catch {
      // Fall back to the plain filename token below.
    }
  }
  const plain = /filename\s*=\s*"([^"]+)"|filename\s*=\s*([^;\r\n]+)/i.exec(header);
  const value = (plain?.[1] ?? plain?.[2])?.trim();
  return value || undefined;
}
