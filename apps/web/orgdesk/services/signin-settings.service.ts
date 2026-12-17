// SPDX-License-Identifier: AGPL-3.0-only

import { OdApiService } from "./od-api.service";

/** `explanation` is in the reader's language, and null when the test passed. */
export type TSignInTest = { at: string; ok: boolean; explanation: string | null };

type TMethod = {
  enabled: boolean;
  /** Null when the settings have changed since. */
  last_test: TSignInTest | null;
};
export type TPasswordMethod = TMethod & { provider: "password" };
export type TGoogleMethod = TMethod & {
  provider: "google";
  client_id: string;
  secret_set: boolean;
  allowed_domains: string[];
  callback_address: string;
};
export type TGoogleChange = Partial<
  Pick<TGoogleMethod, "client_id" | "allowed_domains" | "enabled"> & { client_secret: string }
>;

const URL = "/settings/sign-in/";

class SignInSettingsService extends OdApiService {
  load = () =>
    this.call<{ results: [TGoogleMethod, TPasswordMethod] }>("get", URL).then(({ results: [google, password] }) => ({
      google,
      password,
    }));
  saveGoogle = (values: TGoogleChange) => this.call<TGoogleMethod>("put", `${URL}google/`, values);
  /** Answers with the address to open, or at once with the result. */
  testGoogle = () => this.call<{ address: string | null; last_test: TSignInTest | null }>("post", `${URL}google/test/`);
  switchPassword = (enabled: boolean) => this.call<TPasswordMethod>("put", `${URL}password/`, { enabled });
  testPassword = () => this.call<{ last_test: TSignInTest }>("post", `${URL}password/test/`);
}

export const signInSettingsService = new SignInSettingsService();
