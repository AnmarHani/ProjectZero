// Copyright (c) 2023-present Plane Software, Inc. and contributors
// SPDX-License-Identifier: AGPL-3.0-only
// See the LICENSE file for details.

const ID = /^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$/i;

/** Only request pictures from this item's checked endpoint. Never visit an address from the document. */
export function pictureAddress(number: string, source: string, base: string) {
  const id = source.split(/[?#]/, 1)[0].replace(/\/$/, "").split("/").at(-1);
  if (!id || !ID.test(id)) return;
  const url = new URL(`/api/pz/items/${encodeURIComponent(number)}/`, base);
  url.searchParams.set("picture", id);
  return url.href;
}
