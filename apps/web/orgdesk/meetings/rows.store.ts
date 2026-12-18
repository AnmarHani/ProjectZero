// SPDX-License-Identifier: AGPL-3.0-only

import { chunk } from "lodash-es";
import { observable, runInAction } from "mobx";
import { meetingsService } from "@/orgdesk/services/meetings.service";
import type { TMeeting } from "@/orgdesk/services/meetings.service";

type TService = Pick<typeof meetingsService, "meta" | "read">;

/** The rows of one screen ask one by one within this time, and are loaded together. */
const WAIT = 50;
/** The server takes no more at once. */
const MOST = 200;
/** What was read longer ago is read again when its row is drawn again. The old one stays until then. */
const FRESH = 60_000;

/** The Meetings among the work items on the screen, for their chips (FR-33.2). A new person gets a new store. */
export class MeetingRowsStore {
  /** Null for an item that is not a Meeting, or that the reader may not see as one. */
  private read = observable.map<string, TMeeting | null>({}, { deep: false });
  private wanted = new Set<string>();
  private askedAt = new Map<string, number>();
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
    if (Date.now() - (this.askedAt.get(itemId) ?? -Infinity) < FRESH) return;
    this.askedAt.set(itemId, Date.now());
    this.wanted.add(itemId);
    this.timer ??= setTimeout(this.load, WAIT);
  };

  /** A Meeting that was just saved here shows on its row at once. */
  saved = (meeting: TMeeting): void => {
    this.inUse = { answer: Promise.resolve(true), at: Date.now() };
    this.askedAt.set(meeting.item_id, Date.now());
    runInAction(() => {
      this.hasAny.set(true);
      this.read.set(meeting.item_id, meeting);
    });
  };

  /** Nothing is asked about rows while no project the reader can read has a Meeting. */
  private isInUse = (): Promise<boolean> => {
    if (!this.inUse || Date.now() - this.inUse.at >= FRESH) {
      const answer = this.service
        .meta()
        .then(({ in_use }) => {
          runInAction(() => this.hasAny.set(in_use));
          return in_use;
        })
        .catch(() => {
          // Asked again with the next rows.
          this.inUse = undefined;
          return false;
        });
      this.inUse = { answer, at: Date.now() };
    }
    return this.inUse.answer;
  };

  private load = async () => {
    this.timer = undefined;
    const ids = [...this.wanted];
    this.wanted.clear();
    if (!(await this.isInUse())) return;
    await Promise.all(
      chunk(ids, MOST).map(async (some) => {
        try {
          const { meetings } = await this.service.read(some);
          runInAction(() => {
            for (const id of some) this.read.set(id, meetings[id] ?? null);
          });
        } catch {
          // Asked again when the row is drawn again. Until then it shows what it showed.
          for (const id of some) this.askedAt.delete(id);
        }
      })
    );
  };
}
