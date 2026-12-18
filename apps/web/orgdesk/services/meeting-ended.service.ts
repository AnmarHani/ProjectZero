// SPDX-License-Identifier: AGPL-3.0-only

import { OdApiService } from "./od-api.service";

/** A Meeting that ended while its work item is still open. Times are ISO 8601 in UTC. It names no participant. */
export type TEndedMeeting = {
  item_id: string;
  project_id: string;
  project_identifier: string;
  sequence_id: number;
  name: string;
  starts_at: string;
  ends_at: string;
  /** What the host marked in Calendly: every invitee, some of them, or nothing. */
  no_show: "" | "some" | "all";
  /** The project's first status in the Completed group. Null when it has none, and then "Done" is not offered. */
  done_state_id: string | null;
  /** The project's first status in the Cancelled group. Null when it has none, and then "Didn't happen" is not offered. */
  not_held_state_id: string | null;
};

/** "later" asks again a day later, and "keep_open" never again. Both are the reader's own. */
export type TEndedAnswer = "later" | "keep_open";

class MeetingEndedService extends OdApiService {
  /** At most 10, the most recent first, and how many more wait. */
  list = () => this.call<{ meetings: TEndedMeeting[]; more: number }>("get", "/meetings/ended/");
  answer = (itemId: string, answer: TEndedAnswer) =>
    this.call<void>("post", `/meetings/ended/${encodeURIComponent(itemId)}/`, { answer });
}

export const meetingEndedService = new MeetingEndedService();
