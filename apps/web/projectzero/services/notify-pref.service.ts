// SPDX-License-Identifier: AGPL-3.0-only

import type { TEmailState } from "./email-settings.service";
import { PzApiService } from "./pz-api.service";

/** Where a person hears about one kind of notice. */
export type TNoticeKind = {
  kind: string;
  /** `label` and the name of the group are in the reader's language. */
  group: { key: string; label: string };
  label: string;
  /** It waits for the person, so it always is in the inbox. */
  needs_action: boolean;
  /** Null when there is nothing to choose. */
  in_app: boolean | null;
  email: boolean;
  /** What the organization has decided. */
  email_state: TEmailState;
};

type TChange = Pick<TNoticeKind, "kind"> & Partial<Pick<TNoticeKind, "in_app" | "email">>;

const URL = "/me/notification-preferences/";

class NotifyPrefService extends PzApiService {
  list = () => this.call<{ results: TNoticeKind[] }>("get", URL).then(({ results }) => results);
  /** Gives the whole list, as it is now. */
  save = (changed: TChange) =>
    this.call<{ results: TNoticeKind[] }>("put", URL, { results: [changed] }).then(({ results }) => results);
}

export const notifyPrefService = new NotifyPrefService();
