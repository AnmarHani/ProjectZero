// SPDX-License-Identifier: AGPL-3.0-only

import { PzApiService } from "./pz-api.service";

/** `explanation` is in the reader's language, and null when the test passed. */
export type TSignInTest = { at: string; ok: boolean; explanation: string | null };

type TMethod = {
  enabled: boolean;
  /** Null when the settings have changed since. */
  last_test: TSignInTest | null;
  /** The variable of the server that decides a setting, which is locked then. Usually empty. */
  fixed_by: Partial<Record<"enabled" | "client_id" | "client_secret", string>>;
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

class SignInSettingsService extends PzApiService {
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
