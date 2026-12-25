// SPDX-License-Identifier: AGPL-3.0-only

const KEY = "pz-connect";

/** What the agent asks for, which stands behind the address of the page, or the last one of this tab. */
export function keptQuestion(search: string): string {
  if (search.length > 1) sessionStorage.setItem(KEY, search);
  return sessionStorage.getItem(KEY) ?? "";
}
