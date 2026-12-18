// SPDX-License-Identifier: AGPL-3.0-only

export const FORMATS = ["xlsx", "csv"] as const;
export type TExportFormat = (typeof FORMATS)[number];

/** The parts of a list's query that ask for one page or one group of the screen. The file holds every row. */
const PAGING = new Set(["cursor", "per_page", "group_by", "sub_group_by", "layout"]);

/** The list's query without its paging, as the server's export takes it. */
export const exportQuery = (params: Partial<Record<string, string | boolean>> | undefined) => {
  const query: Record<string, string | boolean> = {};
  for (const [key, value] of Object.entries(params ?? {})) if (value != null && !PAGING.has(key)) query[key] = value;
  return query;
};

/** The display properties that are switched on, such as "state" or "customproperty_<id>". */
export const switchedOnColumns = (displayProperties: object | undefined) =>
  Object.entries(displayProperties ?? {})
    .filter(([, isOn]) => isOn === true)
    .map(([key]) => key);

const AN_ID = /^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$/i;

/** A saved view has an ID. "all-issues", "assigned" and the other ready-made workspace views do not. */
export const savedViewId = (id: string | undefined) => (id && AN_ID.test(id) ? id : null);

/** The name the server gave the file, from `filename*=utf-8''…` or `filename="…"`. */
export const fileNameOf = (contentDisposition: string | undefined) => {
  const encoded = /filename\*=utf-8''([^;]+)/i.exec(contentDisposition ?? "")?.[1];
  if (encoded) {
    try {
      return decodeURIComponent(encoded);
    } catch {
      return undefined;
    }
  }
  return /filename="([^"]+)"/i.exec(contentDisposition ?? "")?.[1];
};
