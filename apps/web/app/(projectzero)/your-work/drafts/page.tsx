// SPDX-License-Identifier: AGPL-3.0-only

import { useTranslation } from "@plane/i18n";
import { DraftsTab } from "@/projectzero/your-work/drafts-tab";
import { OwnTab } from "@/projectzero/your-work/own-tab";
import type { Route } from "./+types/page";

export default function DraftsPage({ params }: Route.ComponentProps) {
  const { t } = useTranslation();
  return (
    <OwnTab params={params} title={t("pz-your-work:tab.drafts")}>
      <DraftsTab workspaceSlug={params.workspaceSlug} />
    </OwnTab>
  );
}
