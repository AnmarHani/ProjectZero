// SPDX-License-Identifier: AGPL-3.0-only

import { PzApiService } from "@/projectzero/services/pz-api.service";
import type { TPersonRef } from "@/projectzero/services/people.service";

/** Days without a time, `2026-01-31`, both included. */
export type TLeaveDays = { starts_on: string; ends_on: string };

export type TLeave = TLeaveDays & {
  stand_in: TPersonRef | null;
  /** They are away today. */
  now: boolean;
  /** Who decides first meanwhile: the stand-in, or their manager. Only while they are away. */
  decides: TPersonRef | null;
};

type TAnswer = { leave: TLeave | null };

/** The leave that a person is on or that comes next. Without `userId` it is that of the signed-in person. */
class LeaveService extends PzApiService {
  private path = (userId?: string) => (userId ? `/people/${userId}/leave/` : "/me/leave/");

  load = (userId?: string) => this.call<TAnswer>("get", this.path(userId)).then(({ leave }) => leave);
  save = (userId: string | undefined, days: TLeaveDays, standIn: string | null, reason?: string) =>
    this.call<TAnswer>("put", this.path(userId), { ...days, stand_in: standIn, reason }).then(({ leave }) => leave);
  end = (userId?: string) => this.call<TAnswer>("delete", this.path(userId)).then(({ leave }) => leave);

  /** Who is away today, and the last day of it. */
  away = () => this.call<{ results: { id: string; until: string }[] }>("get", "/people/away/");
}

export const leaveService = new LeaveService();
