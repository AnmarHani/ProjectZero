// SPDX-License-Identifier: AGPL-3.0-only

import { useTranslation } from "@plane/i18n";
import type { TPortalStep } from "@/orgdesk/services/portal.service";
import { OrgdeskApprovalRoute } from "../route/approval-route";
import { fromChain } from "../route/stops";

type Props = { steps: TPortalStep[]; department: string };

/** What happens to a request of this type once it is sent. */
export function OrgdeskAfterYouSend({ steps, department }: Props) {
  const { t } = useTranslation();
  if (steps.length === 0)
    return (
      <p className="text-body-xs-regular text-secondary">{t("od-new-request:after.no_approval", { department })}</p>
    );
  return (
    <div className="flex flex-col gap-3">
      <OrgdeskApprovalRoute stops={fromChain(steps, department)} direction="down" />
      <p className="text-caption-md-regular text-tertiary">{t("od-approvals:before")}</p>
    </div>
  );
}
