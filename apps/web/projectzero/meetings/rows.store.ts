// SPDX-License-Identifier: AGPL-3.0-only

import { chunk } from "lodash-es";
import { observable, runInAction } from "mobx";
import { meetingsService } from "@/projectzero/services/meetings.service";
import type { TMeeting } from "@/projectzero/services/meetings.service";

type TService = Pick<typeof meetingsService, "meta" | "read">;
type TRequest = { id: string; at: number };

/** The rows of one screen ask one by one within this time, and are loaded together. */
const WAIT = 50;
/** The server takes no more at once. */
const MOST = 200;
/** What was read longer ago is read again when its row is drawn again. The old one stays until then. */
const FRESH = 60_000;

/** The Meetings among the work items on the screen, for their chips. A new person gets a new store. */
export class MeetingRowsStore {
  /** Null for an item that is not a Meeting, or that the reader may not see as one. */
  private read = observable.map<string, TMeeting | null>({}, { deep: false });
  private wanted = new Map<string, TRequest>();
  private latest = new Map<string, TRequest>();
  private timer?: ReturnType<typeof setTimeout>;
  /** Whether a project the reader can read has a Meeting, and when that was asked. */
  private inUse?: { answer: Promise<boolean>; at: number };
  private hasAny = observable.box(false);

  constructor(private service: TService = meetingsService) {}

  /** Whether a project the reader can read has a Meeting, as last asked. False until then. */
  get hasMeetings(): boolean {
    return this.hasAny.get();
  }

  /** For a view that shows a column for Meetings only where there are any. */
  askWhetherInUse = (): void => void this.isInUse();

  /** The Meeting of this item. Undefined until it is known, or when it is not one. */
  meetingOf = (itemId: string): TMeeting | undefined => this.read.get(itemId) ?? undefined;

  /** To be called in an effect of an item that is drawn, and for no other item. */
  want = (itemId: string): void => {
    const at = Date.now();
    if (at - (this.latest.get(itemId)?.at ?? -Infinity) < FRESH) return;
    const request = { id: itemId, at };
    this.latest.set(itemId, request);
    this.wanted.set(itemId, request);
    this.timer ??= setTimeout(this.load, WAIT);
  };

  /** A Meeting that was just saved here shows on its row at once. */
  saved = (meeting: TMeeting): void => {
    this.inUse = { answer: Promise.resolve(true), at: Date.now() };
    this.wanted.delete(meeting.item_id);
    this.latest.set(meeting.item_id, { id: meeting.item_id, at: Date.now() });
    runInAction(() => {
      this.hasAny.set(true);
      this.read.set(meeting.item_id, meeting);
    });
  };

  /** A detail read confirmed that this item is no longer a visible meeting. */
  forget = (itemId: string): void => {
    this.wanted.delete(itemId);
    this.latest.delete(itemId);
    runInAction(() => this.read.delete(itemId));
  };

  /** Nothing is asked about rows while no project the reader can read has a Meeting. */
  private isInUse = (): Promise<boolean> => {
    if (!this.inUse || Date.now() - this.inUse.at >= FRESH) {
      const answer: Promise<boolean> = this.service
        .meta()
        .then(({ in_use }) => {
          if (this.inUse?.answer !== answer) return this.hasMeetings;
          runInAction(() => {
            this.hasAny.set(in_use);
            if (!in_use) {
              this.read.clear();
              this.latest.clear();
            }
          });
          return in_use;
        })
        .catch(() => {
          if (this.inUse?.answer !== answer) return this.hasMeetings;
          // Asked again with the next rows.
          this.inUse = undefined;
          this.latest.clear();
          return false;
        });
      this.inUse = { answer, at: Date.now() };
    }
    return this.inUse.answer;
  };

  private load = async () => {
    this.timer = undefined;
    const requests = [...this.wanted.values()];
    this.wanted.clear();
    if (!requests.length || !(await this.isInUse())) return;
    await Promise.all(
      chunk(requests, MOST).map(async (some) => {
        try {
          const { meetings } = await this.service.read(some.map(({ id }) => id));
          runInAction(() => {
            // A later edit or revocation wins even if the two requests started in the same millisecond.
            for (const request of some) {
              const { id } = request;
              if (this.latest.get(id) === request) this.read.set(id, meetings[id] ?? null);
            }
          });
        } catch (error) {
          const code = (error as { code?: string })?.code;
          for (const request of some) {
            if (this.latest.get(request.id) !== request) continue;
            if (code === "forbidden" || code === "not_found") this.forget(request.id);
            else this.latest.delete(request.id);
          }
        }
      })
    );
  };
}
