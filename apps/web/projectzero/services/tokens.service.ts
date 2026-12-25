// SPDX-License-Identifier: AGPL-3.0-only

import type {
  TArea,
  TGoesOn,
  TNewToken,
  TNotStarted,
  TRotation,
  TServiceAccount,
  TServiceAccountDetail,
  TServiceAccountName,
  TServiceAccountValues,
  TToken,
  TTokenRules,
  TTokenValues,
} from "@/projectzero/tokens/types";
import { PzApiService } from "./pz-api.service";

type TList<T> = { results: T[] };
type TPage = TList<TToken> & { next_cursor: string; next_page_results: boolean };

/** Asked for with `reason_required` when the token of an account opens to the reader what the account has sent. */
type TWhy = { reason?: string };

const one = (accountId: string) => `/service-accounts/${accountId}/`;

class TokensService extends PzApiService {
  /** The tokens of one account: of this service account, or the reader's own. Both answer alike. */
  of = (accountId?: string) => {
    const path = accountId ? `${one(accountId)}tokens/` : "/me/tokens/";
    return {
      list: () => this.call<TList<TToken>>("get", path).then(({ results }) => results),
      make: (values: TTokenValues & TWhy & { expires_at: string | null }) => this.call<TNewToken>("post", path, values),
      change: (id: string, values: TTokenValues & TWhy) => this.call<TToken>("patch", `${path}${id}/`, values),
      rotate: (id: string, values: TRotation & TWhy) => this.call<TNewToken>("post", `${path}${id}/rotate/`, values),
      revoke: (id: string) =>
        this.call<{ goes_on: TGoesOn[] }>("delete", `${path}${id}/`).then(({ goes_on }) => goes_on),
    };
  };

  areas = () => this.call<TList<TArea>>("get", "/me/tokens/areas/").then(({ results }) => results);

  /** Every token of the organization. All of them, because the filters on the page count over the whole list. */
  all = async (): Promise<TToken[]> => {
    const found: TToken[] = [];
    let cursor = "";
    do {
      // Each page names the next one.
      // oxlint-disable-next-line no-await-in-loop
      const page = await this.call<TPage>("get", `/tokens/?per_page=100${cursor && `&cursor=${cursor}`}`);
      found.push(...page.results);
      cursor = page.next_page_results ? page.next_cursor : "";
    } while (cursor);
    return found;
  };
  revokeAny = (id: string) => this.call<void>("delete", `/tokens/${id}/`);

  rules = () => this.call<TTokenRules>("get", "/settings/tokens/");
  /** Refused with `tokens_affected` until it is confirmed, if it stops or shortens tokens that people work with. */
  saveRules = (rules: TTokenRules, confirm = false) =>
    this.call<TTokenRules>("put", "/settings/tokens/", { ...rules, confirm });

  accounts = () => this.call<TList<TServiceAccount>>("get", "/service-accounts/").then(({ results }) => results);
  names = () => this.call<TList<TServiceAccountName>>("get", "/service-accounts/names/").then(({ results }) => results);
  account = (id: string) => this.call<TServiceAccountDetail>("get", one(id));
  makeAccount = (values: TServiceAccountValues) =>
    this.call<TServiceAccountDetail>("post", "/service-accounts/", values);
  changeAccount = (id: string, values: TServiceAccountValues, reason?: string) =>
    this.call<TServiceAccountDetail>("patch", one(id), { ...values, reason });
  deleteAccount = (id: string) => this.call<void>("delete", one(id));
  pause = (id: string) => this.call<TServiceAccountDetail>("post", `${one(id)}pause/`);
  resume = (id: string) =>
    this.call<TServiceAccountDetail & { not_started: TNotStarted[] }>("post", `${one(id)}resume/`);
  setPicture = (id: string, file: File | null) => {
    if (!file) return this.call<TServiceAccountDetail>("delete", `${one(id)}picture/`);
    const form = new FormData();
    form.append("picture", file);
    return this.call<TServiceAccountDetail>("put", `${one(id)}picture/`, form);
  };
}

export const tokensService = new TokensService();
