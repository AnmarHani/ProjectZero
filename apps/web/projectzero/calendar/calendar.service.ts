// Copyright (c) 2023-present Plane Software, Inc. and contributors
// SPDX-License-Identifier: AGPL-3.0-only
// See the LICENSE file for details.

import { PzApiService } from "@/projectzero/services/pz-api.service";
import type { AssignmentPage } from "@/projectzero/work-surfaces/assignment-days";

export type Person = { id: string; name: string };
export type Participant = { id: string | null; name: string };
type MeetingFields = { id: string; title: string; starts_at: string; ends_at: string; place: string; join_url: string };
export type MeetingInput = MeetingFields & { attendee_ids: string[] };
export type MeetingRow = MeetingFields & {
  host: Participant | null;
  attendees: Participant[];
  hosting: boolean;
  attending: boolean;
  shared_by: string[];
  source: "manual" | "calendly";
  cancelled: boolean;
  can_edit: boolean;
  item_key: string | null;
};
export type CalendarData = {
  results: MeetingRow[];
  shared_by: Person[];
  shared_with: Person[];
  open_tasks?: Record<string, number>;
};
export type Connection = {
  connected: boolean;
  account: string;
  state: "off" | "ok" | "pending" | "failing" | "refused";
  last_ok_at: string | null;
  problem: string | null;
  following: number;
};

const calendar = "/meetings/calendar/";
const calendly = "/meetings/calendly/";

class CalendarService extends PzApiService {
  assigned = (start: string, end: string, shared: boolean, page: number) =>
    this.call<AssignmentPage>("get", "/meetings/assigned/", undefined, {
      params: { start, end, shared: shared ? 1 : undefined, page },
    });
  list = (start: string, end: string) =>
    this.call<CalendarData>("get", calendar, undefined, { params: { start, end } });
  create = (input: MeetingInput) => this.call<MeetingRow>("post", calendar, input);
  edit = (input: MeetingInput) => this.call<MeetingRow>("put", `${calendar}${input.id}/`, input);
  remove = (id: string) => this.call<void>("delete", `${calendar}${id}/`);
  people = (q: string) => this.call<{ results: Person[] }>("get", "/meetings/people/", undefined, { params: { q } });
  share = (id: string, grant: boolean) => this.call<void>(grant ? "put" : "delete", `/meetings/shares/${id}/`);
  status = () => this.call<Connection>("get", calendly);
  connect = (token: string) => this.call<Connection>("put", calendly, { token });
  disconnect = () => this.call<Connection>("delete", calendly);
  readNow = () => this.call<Connection>("post", `${calendly}read-now/`);
}

export const calendarService = new CalendarService();
