// SPDX-License-Identifier: AGPL-3.0-only

import { OdApiService } from "./od-api.service";

/** How the connection to Calendly stands. The token itself never comes back. */
export type TCalendlyState = "off" | "ok" | "failing" | "refused" | "unreadable";

export type TMeetingSettings = {
  calendly: {
    state: TCalendlyState;
    /** The name of the Calendly account whose token is saved. */
    account: string;
    connected_at: string | null;
    token_set: boolean;
    /** Of the last readings. Times are ISO 8601. */
    status: {
      state?: "ok" | "failing" | "refused";
      last_ok_at?: string;
      last_try_at?: string;
      failing_since?: string;
      problem?: string;
    };
    /** How many Meetings follow Calendly now. */
    following: number;
  };
  /** How far ahead Calendly is read, and how often. */
  window_days: number;
  interval_minutes: number;
};

/** The result of "Test the connection", with the server's sentence in the reader's language. */
export type TCalendlyTest = { ok: boolean; account: string; problem: string | null; explanation: string; at: string };

/** A project as an event type's link names it. */
export type TLinkedProject = { id: string; label: string; archived: boolean };

/** One of Calendly's event types, joined with its link. `active` is null while Calendly cannot be read. */
export type TEventType = {
  uri: string;
  name: string;
  owner: string;
  kind: string;
  active: boolean | null;
  /** Deleted in Calendly, or no longer listed there, while a link still points at it. */
  gone: boolean;
  project: TLinkedProject | null;
};

export type TEventTypes = {
  results: TEventType[];
  /** The projects the reader may link to, without archived ones. */
  projects: { id: string; label: string }[];
  /** Why Calendly's list could not be read; the rows are then the saved links. */
  problem: string | null;
};

class MeetingSettingsService extends OdApiService {
  load = () => this.call<TMeetingSettings>("get", "/settings/meetings/");
  /** Checks the token with Calendly first. A refusal is `422 calendly_check_failed` or `409 other_organization`. */
  connect = (token: string) => this.call<TMeetingSettings>("put", "/settings/meetings/calendly/", { token });
  test = () => this.call<TCalendlyTest>("post", "/settings/meetings/calendly/test/");
  disconnect = () => this.call<void>("delete", "/settings/meetings/calendly/");
  /** `429 too_soon` within a minute of the last reading. */
  eventTypes = () => this.call<TEventTypes>("get", "/settings/meetings/calendly/event-types/");
  /** Links, moves or removes (`project: null`) the link of one event type, and gives its row back. */
  link = (eventType: string, project: string | null) =>
    this.call<TEventType>("put", "/settings/meetings/calendly/links/", { event_type: eventType, project });
  readNow = () => this.call<void>("post", "/settings/meetings/calendly/read-now/");
}

export const meetingSettingsService = new MeetingSettingsService();
