// SPDX-License-Identifier: AGPL-3.0-only

import type { TNoticeKind } from "@/projectzero/services/notify-pref.service";

type TGroup = TNoticeKind["group"] & { kinds: TNoticeKind[] };

/** The kinds under the heading of their group, in the order of the server. A group without a kind is left out. */
export function inGroups(kinds: TNoticeKind[]) {
  const groups = new Map<string, TGroup>();
  for (const kind of kinds) {
    const group = groups.get(kind.group.key);
    if (group) group.kinds.push(kind);
    else groups.set(kind.group.key, { ...kind.group, kinds: [kind] });
  }
  return [...groups.values()];
}
