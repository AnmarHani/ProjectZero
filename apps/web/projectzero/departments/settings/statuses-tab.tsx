// Copyright (c) 2023-present Plane Software, Inc. and contributors
// SPDX-License-Identifier: AGPL-3.0-only
// See the LICENSE file for details.

import { useTranslation } from "@plane/i18n";
import { SettingsHeading } from "@/components/settings/heading";
import { RequestStatuses } from "@/projectzero/statuses/request-statuses";
import { SetList } from "@/projectzero/statuses/set-list";

export function DepartmentStatusesTab({ department }: { department: string }) {
  const { t } = useTranslation();
  return (
    <div className="flex flex-col gap-10">
      <section className="flex flex-col gap-4">
        <SettingsHeading variant="h6" title={t("pz-settings:pages.statuses")} description={t("pz-statuses:about")} />
        <SetList department={department} />
      </section>
      <RequestStatuses department={department} />
    </div>
  );
}
