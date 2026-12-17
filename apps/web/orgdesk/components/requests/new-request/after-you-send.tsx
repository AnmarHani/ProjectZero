// SPDX-License-Identifier: AGPL-3.0-only

import { useTranslation } from "@plane/i18n";
import type { TPortalStep } from "@/orgdesk/services/portal.service";

type Props = { steps: TPortalStep[]; department: string };

/** What happens to a request of this type once it is sent. */
export function OrgdeskAfterYouSend({ steps, department }: Props) {
  const { t } = useTranslation();
  return (
    <p className="text-body-xs-regular text-secondary">
      {t("od-new-request:after.text", { n: steps.length, department })}
    </p>
  );
}
