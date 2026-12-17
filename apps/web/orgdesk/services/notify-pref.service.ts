// SPDX-License-Identifier: AGPL-3.0-only

import { OdApiService } from "./od-api.service";

/** Where a person wants one kind of notice. */
export type TNoticeKind = {
  kind: string;
  /** In the reader's language. Null for kinds that are not about requests and approvals. */
  label: string | null;
  /** Such a kind cannot be switched off. */
  needs_action: boolean;
  in_app: boolean;
  email: boolean;
};

const URL = "/me/notification-preferences/";

class NotifyPrefService extends OdApiService {
  list = () => this.call<{ results: TNoticeKind[] }>("get", URL).then(({ results }) => results);
  /** Gives the whole list, as it is now. */
  save = (changed: TNoticeKind) =>
    this.call<{ results: TNoticeKind[] }>("put", URL, { results: [changed] }).then(({ results }) => results);
}

export const notifyPrefService = new NotifyPrefService();
