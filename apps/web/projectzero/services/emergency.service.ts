// SPDX-License-Identifier: AGPL-3.0-only

import type { IIssueActivity, IUserLite, TIssuePriorities, TStateGroups } from "@plane/types";
import type { TField, TItemValues } from "@/projectzero/fields/types";
import { PzApiService } from "./pz-api.service";

type TComment = {
  id: string;
  actor_detail: IUserLite;
  comment_html: string;
  created_at: string;
  edited_at: string | null;
};
type TFile = {
  id: string;
  attributes: { name: string; size: number };
  /** A borrowed item requires a current emergency grant on every download. */
  asset_url: string;
};

export type TMeetingPerson = {
  kind?: "invitee" | "guest";
  name: string;
  email?: string;
  /** The account that has this address. It says only that the person is in the organization. */
  user_id: string | null;
  answers?: { question: string; answer: string }[];
};

/** The Meeting part of a work item. Times are ISO 8601 in UTC. */
export type TReadOnlyMeeting = {
  item_id: string;
  starts_at: string;
  ends_at: string;
  place_kind: "" | "physical" | "online" | "phone" | "other";
  place: string;
  join_url: string;
  hosts: { name: string; user_id: string | null }[];
  people: TMeetingPerson[];
  /** How many are left out of `people`. */
  more_people: number;
  moved: { at: string; from: string } | null;
  cancelled: { at: string; by: "host" | "invitee" | ""; reason: string } | null;
  /** What was removed because the meeting is old. */
  emptied: "" | "answers" | "people";
  can_edit: boolean;
};

export type TReadOnlyItem = {
  id: string;
  name: string;
  description_html: string | null;
  priority: TIssuePriorities | null;
  start_date: string | null;
  target_date: string | null;
  created_at: string;
  created_by: string | null;
  state: { name: string; name_ar: string; color: string; group: TStateGroups } | null;
  labels: { id: string; name: string; name_ar: string; color: string }[];
  assignees: IUserLite[];
  comments: TComment[];
  issue_attachments: TFile[];
  activity: IIssueActivity[];
  pz: {
    number: string;
    /** Null for who may open the item in Plane as well. */
    access: { reason: string; expires_at: string } | null;
    /** Only the fields that hold a value on this item, and only those the reader may see. */
    fields: TField[];
    values: TItemValues;
    meeting: TReadOnlyMeeting | null;
  };
};

const address = (number: string) => `/items/${encodeURIComponent(number)}/`;

/** A request has a page of its own. */
export type TOpened = "work_item" | "request";

class EmergencyService extends PzApiService {
  open = (number: string, reason: string) =>
    this.call<{ expires_at: string; kind: TOpened }>("post", `${address(number)}emergency-access/`, { reason });
  end = (number: string) => this.call<void>("delete", `${address(number)}emergency-access/`);
  read = (number: string) => this.call<TReadOnlyItem>("get", address(number));
}

export const emergencyService = new EmergencyService();
