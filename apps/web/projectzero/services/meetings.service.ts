// SPDX-License-Identifier: AGPL-3.0-only

import type { TReadOnlyMeeting } from "./emergency.service";
import { PzApiService } from "./pz-api.service";

/** A Meeting as `meetings/read/` gives it. Times are ISO 8601 in UTC. */
export type TMeeting = TReadOnlyMeeting & {
  /** Calendly has not made the join link yet, or could not make it. */
  join_state: "" | "pending" | "failed";
  source: "manual" | "calendly";
  /** Its time, place and participants are Calendly's and are changed there. */
  set_in_calendly: boolean;
};

/** What a person can set on a Meeting. A participant keeps their answers while their address stays the same. */
export type TMeetingInput = {
  starts_at: string;
  ends_at: string;
  place: string;
  join_url: string;
  people: { name: string; email: string }[];
};

/** Creation needs both times. On edits the server preserves all omitted fields. */
export type TMeetingEdit = Partial<TMeetingInput>;

class MeetingsService extends PzApiService {
  calendars = () => this.call<{ results: { id: string; name: string }[] }>("get", "/meetings/people/?calendars=1");
  /** `in_use` says whether a project the reader can read has a Meeting, so that nothing is asked where there is none. */
  meta = () => this.call<{ type_id: string; in_use: boolean }>("get", "/meetings/meta/");
  /** The Meetings among these items. An item that is not one, or that is closed to the reader, is absent. */
  read = (ids: string[]) => this.call<{ meetings: Record<string, TMeeting> }>("post", "/meetings/read/", { ids });
  /** Changes a Meeting that does not follow Calendly. The server also moves the item's start and due dates. */
  write = (itemId: string, meeting: TMeetingEdit) => this.call<TMeeting>("put", `/items/${itemId}/meeting/`, meeting);
}

export const meetingsService = new MeetingsService();
