// SPDX-License-Identifier: AGPL-3.0-only

import type { TReadOnlyMeeting } from "./emergency.service";
import { OdApiService } from "./od-api.service";

/** A Meeting as `meetings/read/` gives it. Times are ISO 8601 in UTC. */
export type TMeeting = TReadOnlyMeeting & {
  /** Calendly has not made the join link yet, or could not make it. */
  join_state: "" | "pending" | "failed";
  source: "manual" | "calendly";
  /** Its time, place and participants are Calendly's and are changed there (FR-33.18). */
  set_in_calendly: boolean;
};

class MeetingsService extends OdApiService {
  /** `in_use` says whether a project the reader can read has a Meeting, so that nothing is asked where there is none. */
  meta = () => this.call<{ type_id: string; in_use: boolean }>("get", "/meetings/meta/");
  /** The Meetings among these items. An item that is not one, or that is closed to the reader, is absent. */
  read = (ids: string[]) => this.call<{ meetings: Record<string, TMeeting> }>("post", "/meetings/read/", { ids });
}

export const meetingsService = new MeetingsService();
