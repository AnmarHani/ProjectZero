// Copyright (c) 2023-present Plane Software, Inc. and contributors
// SPDX-License-Identifier: AGPL-3.0-only
// See the LICENSE file for details.

import { useTranslation } from "@plane/i18n";
import { SettingsHeading } from "@/components/settings/heading";

import { SetList } from "@/projectzero/statuses/set-list";

export function StatusesOverview() {
  const { t } = useTranslation();
  return (
    <section className="flex flex-col gap-4">
      <SettingsHeading title={t("pz-settings:pages.statuses")} description={t("pz-statuses:about")} />
      <SetList />
    </section>
  );
}
