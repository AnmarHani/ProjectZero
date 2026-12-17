// SPDX-License-Identifier: AGPL-3.0-only

import type { IIssueActivity, IUserLite, TIssuePriorities, TStateGroups } from "@plane/types";
import { OdApiService } from "./od-api.service";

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
  /** Works without signing in, for a while. A later answer has a new one. */
  asset_url: string;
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
  od: {
    number: string;
    /** Null for who may open the item in Plane as well. */
    access: { reason: string; expires_at: string } | null;
  };
};

const address = (number: string) => `/items/${encodeURIComponent(number)}/`;

class EmergencyService extends OdApiService {
  open = (number: string, reason: string) =>
    this.call<{ expires_at: string }>("post", `${address(number)}emergency-access/`, { reason });
  read = (number: string) => this.call<TReadOnlyItem>("get", address(number));
}

export const emergencyService = new EmergencyService();
