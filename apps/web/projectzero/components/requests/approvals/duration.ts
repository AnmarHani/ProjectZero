// Copyright (c) 2023-present Plane Software, Inc. and contributors
// SPDX-License-Identifier: AGPL-3.0-only
// See the LICENSE file for details.

import { useTranslation } from "@plane/i18n";
import { listOf } from "@/projectzero/components/personal-tasks/schedule";

export const WORKING_HOUR = 60;
export const WORKING_DAY = 8 * WORKING_HOUR;

export function useApprovalDuration() {
  const { t, currentLocale } = useTranslation();
  return (minutes: number) => {
    if (minutes < 1) return t("pz-approvals:duration.under_minute");
    minutes = Math.ceil(minutes);
    const days = Math.floor(minutes / WORKING_DAY);
    const hours = Math.floor((minutes % WORKING_DAY) / WORKING_HOUR);
    const rest = Math.round(minutes % WORKING_HOUR);
    return listOf(
      [
        ...(days ? [t("pz-approvals:duration.days", { n: days })] : []),
        ...(hours ? [t("pz-approvals:duration.hours", { n: hours })] : []),
        ...(rest || (!days && !hours) ? [t("pz-approvals:duration.minutes", { n: rest })] : []),
      ],
      currentLocale
    );
  };
}
