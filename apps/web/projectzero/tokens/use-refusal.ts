// SPDX-License-Identifier: AGPL-3.0-only

import { useTranslation } from "@plane/i18n";
import { refusalMessage } from "@/projectzero/access/people-and-roles/helpers";
import type { TPzError } from "@/projectzero/services/pz-api.service";

/** What the server said no to, with the names of the permissions if it was about those. */
export function useRefusal() {
  const { t } = useTranslation();
  return (refusal: unknown) =>
    refusalMessage(refusal as TPzError, t("pz-common:try_again"), t, (permissions) =>
      t("pz-people-and-roles:missing_permissions", { permissions })
    );
}
