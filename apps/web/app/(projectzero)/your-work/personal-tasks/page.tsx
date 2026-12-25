// SPDX-License-Identifier: AGPL-3.0-only

import { useTranslation } from "@plane/i18n";
import { PersonalTasksRoot } from "@/projectzero/components/personal-tasks/root";
import { OwnTab } from "@/projectzero/your-work/own-tab";
import type { Route } from "./+types/page";

export default function PersonalTasksPage({ params }: Route.ComponentProps) {
  const { t } = useTranslation();
  return (
    <OwnTab params={params} title={t("pz-personal:tab")}>
      <PersonalTasksRoot />
    </OwnTab>
  );
}
