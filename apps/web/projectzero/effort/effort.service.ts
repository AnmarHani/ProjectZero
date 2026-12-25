// SPDX-License-Identifier: AGPL-3.0-only

import { PzApiService } from "@/projectzero/services/pz-api.service";

/** In minutes. `estimate` is null where nobody estimated. `logged` is the time of everybody together. */
export type TEffort = { estimate: number | null; logged: number };
type TSeveral = { minutes_a_day: number; items: Record<string, TEffort> };

const AT_ONCE = 500;
const WAIT = 20;

class EffortService extends PzApiService {
  private batch: { ids: string[]; answer: Promise<TSeveral> } | null = null;

  /** The rows of a list ask one by one, and those that ask in the same moment go out together. Null for an item that
   *  has no estimate to show, such as a request. */
  item = async (id: string): Promise<(TEffort & { minutes_a_day: number }) | null> => {
    if (!this.batch || this.batch.ids.length === AT_ONCE) this.batch = this.open();
    this.batch.ids.push(id);
    const { items, minutes_a_day } = await this.batch.answer;
    return items[id] ? { ...items[id], minutes_a_day } : null;
  };

  /** What a day in an estimate stands for: the usual working day of the organization's calendar. */
  minutesADay = async () => (await this.several([])).minutes_a_day;

  set = (id: string, minutes: number | null) => this.call<TEffort>("put", `/items/${id}/effort/`, { minutes });

  private several = (ids: string[]) => this.call<TSeveral>("post", "/items/effort/read/", { ids });

  private open() {
    const ids: string[] = [];
    const answer = new Promise((resolve) => setTimeout(resolve, WAIT)).then(() => {
      if (this.batch?.ids === ids) this.batch = null;
      return this.several(ids);
    });
    return { ids, answer };
  }
}

export const effortService = new EffortService();
