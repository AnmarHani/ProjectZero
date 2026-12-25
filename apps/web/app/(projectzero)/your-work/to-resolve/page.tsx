// SPDX-License-Identifier: AGPL-3.0-only

import { useTranslation } from "@plane/i18n";
import { ToResolveTab } from "@/projectzero/components/requests/resolve/to-resolve-tab";
import { OwnTab } from "@/projectzero/your-work/own-tab";
import type { Route } from "./+types/page";

export default function ToResolvePage({ params }: Route.ComponentProps) {
  const { t } = useTranslation();
  return (
    <OwnTab params={params} title={t("pz-requests:tab.to_resolve")}>
      <ToResolveTab />
    </OwnTab>
  );
}
