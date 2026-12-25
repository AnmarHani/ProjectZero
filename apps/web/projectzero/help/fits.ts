// SPDX-License-Identifier: AGPL-3.0-only

import { sortBy } from "lodash-es";
import type { THelpEntry } from "@/projectzero/services/help.service";

const partsOf = (address: string) => address.split("/").filter(Boolean);

/** How many parts of the address a place names, or 0 if the page is not there. Pages below a place belong to it. */
function depth(place: string, page: string[]) {
  const parts = partsOf(place);
  return parts.length <= page.length && parts.every((part, at) => part === "*" || part === page[at]) ? parts.length : 0;
}

/** The articles that fit a page of the app, the closest first. `pathname` begins with the organization. */
export function fitting<T extends Pick<THelpEntry, "places">>(articles: T[], pathname: string, most: number): T[] {
  const page = partsOf(pathname).slice(1);
  const depthOf = ({ places }: T) => Math.max(0, ...places.map((place) => depth(place, page)));
  return sortBy(articles.filter(depthOf), (article) => -depthOf(article)).slice(0, most);
}
