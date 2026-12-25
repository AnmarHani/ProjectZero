// SPDX-License-Identifier: AGPL-3.0-only

import type { IUserLite } from "@plane/types";
import { translateLiteral } from "@/projectzero/i18n/literal";

/** The one that stands on what automations write. The server has the same in `org/automation_account.py`. */
export const AUTOMATION_ID = "00000000-0000-4000-8000-00006175746f";

let known: IUserLite | undefined;

/** It is no member, so no list of people has it. */
export function automation(): IUserLite {
  const name = translateLiteral("Automation");
  if (known?.display_name !== name)
    known = {
      id: AUTOMATION_ID,
      display_name: name,
      first_name: name,
      last_name: "",
      avatar_url: "/automation.svg",
      is_bot: true,
    };
  return known;
}
