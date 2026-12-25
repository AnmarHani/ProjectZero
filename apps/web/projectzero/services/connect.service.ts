// SPDX-License-Identifier: AGPL-3.0-only

import { AuthService } from "@/services/auth.service";
import type { TAreas, TTokenPlace } from "@/projectzero/tokens/types";
import { PzApiService } from "./pz-api.service";

/** The program that asks. */
export type TAsking = {
  name: string;
  /** Where the browser goes afterwards. */
  host: string;
  /** The host that says who the program is. Null for one that registered itself. */
  home: string | null;
  /** Why the name may be false: it runs on this computer, or nobody vouches for it. */
  doubt: "local" | "unproven" | null;
  /** The address that tells the program no. */
  back: string;
};
export type TAllowed = { areas: TAreas; places: TTokenPlace[] | null; expires_at: string | null };

const auth = new AuthService();

/** `question` is what the program put behind the address of the page, from "?" on. The server reads it unchanged. */
class ConnectService extends PzApiService {
  ask = (question: string) => this.call<TAsking>("get", `/connect/${question}`);

  /** Gives the address that takes the answer to the program. */
  allow = async (question: string, allowed: TAllowed) => {
    const { csrf_token: token } = await auth.requestCSRFToken();
    const { to } = await this.call<{ to: string }>("post", `/connect/${question}`, allowed, {
      headers: { "X-CSRFToken": token },
    });
    return to;
  };
}

export const connectService = new ConnectService();
