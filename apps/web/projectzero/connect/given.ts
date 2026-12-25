// SPDX-License-Identifier: AGPL-3.0-only

import { hasAll } from "@/projectzero/tokens/model";
import type { TArea, TAreas, TTokenPlace } from "@/projectzero/tokens/types";

type Translate = (key: string, values?: Record<string, unknown>) => string;
type TChosen = { areas: TAreas; places: TTokenPlace[] | null; until: string | null | undefined };

const MOST_NAMES = 2;

/** What a click on "Allow" gives, in one line: "Reads everything, everywhere, until Jan 23, 2027." */
export function givenText({ areas, places, until }: TChosen, offered: TArea[], t: Translate): string {
  const given = offered.filter(({ area }) => areas[area]);
  const changed = given.filter(({ area }) => areas[area] === "write");
  const textOf = (some: TArea[], isAll: boolean) => {
    if (isAll) return t("pz-connect:given.everything");
    if (some.length > MOST_NAMES) return t("pz-connect:given.areas", { count: some.length });
    return some.map(({ name }) => name).join(t("pz-tokens:comma"));
  };
  const read = textOf(given, given.length === offered.length);
  const canChangeAll = hasAll(areas, offered, "write");
  let what = t("pz-connect:given.read", { areas: read });
  if (canChangeAll || changed.length === given.length) what = t("pz-connect:given.write", { areas: read });
  else if (changed.length > 0) what = t("pz-connect:given.both", { areas: read, changed: textOf(changed, false) });
  return t("pz-connect:given.line", {
    what,
    where: places ? t("pz-connect:given.places", { count: places.length }) : t("pz-connect:given.everywhere"),
    until: until ? t("pz-connect:given.until", { date: until }) : t("pz-connect:given.never"),
  });
}
