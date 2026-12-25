// SPDX-License-Identifier: AGPL-3.0-only

import type { IUserLite } from "@plane/types";

/**
 * Puts the signed-in person first as "Me" while keeping their real ID as the value so Plane's adapter can read the
 * chip. The `@me` token belongs to the Advanced panel.
 */
export function withMeOption(members: IUserLite[], currentUserId: string | undefined, meLabel: string): IUserLite[] {
  if (!currentUserId) return members;
  const me = members.find((member) => member.id === currentUserId);
  if (!me) return members;
  return [{ ...me, display_name: meLabel }, ...members.filter((member) => member.id !== currentUserId)];
}
