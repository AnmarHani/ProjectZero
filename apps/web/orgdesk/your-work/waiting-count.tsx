// SPDX-License-Identifier: AGPL-3.0-only

import { useTranslation } from "@plane/i18n";
import { getNumberCount } from "@plane/utils";
import { CountChip } from "@/components/common/count-chip";

/** How many things wait for the person, in Plane's count chip. Nothing when nothing waits. */
export function WaitingCount({ count }: { count?: number | null }) {
  const { t } = useTranslation();
  if (!count) return null;
  return (
    <span className="ms-auto inline-flex">
      <span className="sr-only">{t("od-requests:waiting_for_you", { count })}</span>
      <span aria-hidden="true" className="inline-flex">
        <CountChip count={getNumberCount(count)} />
      </span>
    </span>
  );
}
