// SPDX-License-Identifier: AGPL-3.0-only

import { OdApiService } from "./od-api.service";

export const SECURITIES = ["tls", "ssl", "none"] as const;
export type TSecurity = (typeof SECURITIES)[number];

/** `host` is empty while email is off. */
export type TRelay = {
  host: string;
  port: number;
  security: TSecurity;
  username: string;
  from_address: string;
};

/** `explanation` is in the reader's language, `relay_reply` in the relay's own words. */
export type TEmailReport = {
  ok: boolean;
  to: string;
  explanation: string | null;
  relay_reply: string;
  at: string;
};

export type TEmailSettings = TRelay & {
  enabled: boolean;
  password_set: boolean;
  /** There is a username but no password, for example after a change of the server. */
  password_required: boolean;
  last_test: TEmailReport | null;
};

export type TFailedEmail = {
  id: string;
  /** Empty for a reminder about a personal task. */
  recipient: string;
  kind: string;
  created_at: string;
  attempts: number;
  reason: string;
  /** Null when it is not tried again by itself. */
  next_attempt_at: string | null;
};

class EmailSettingsService extends OdApiService {
  load = () => this.call<TEmailSettings>("get", "/settings/email/");
  save = (relay: TRelay & { password?: string }) => this.call<TEmailSettings>("put", "/settings/email/", relay);
  test = (to: string) => this.call<TEmailReport>("post", "/settings/email/test/", { to });
  failures = () => this.call<{ results: TFailedEmail[]; total: number }>("get", "/settings/email/failures/");
  retry = (id: string) => this.call<{ queued: number }>("post", `/settings/email/failures/${id}/retry/`);
  retryAll = () => this.call<{ queued: number }>("post", "/settings/email/failures/retry-all/");
}

export const emailSettingsService = new EmailSettingsService();
