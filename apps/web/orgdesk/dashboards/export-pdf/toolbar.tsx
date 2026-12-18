// SPDX-License-Identifier: AGPL-3.0-only

import { useTranslation } from "@plane/i18n";
import { label } from "@/orgdesk/i18n/label";
import type { TDashboard } from "../types";
import { OrgdeskExportPdf } from "./export-pdf";

/** "Export PDF" registered in the dashboard header toolbar. */
export function OrgdeskExportPdfToolbar({ dashboard }: { dashboard: TDashboard }) {
  const { currentLocale } = useTranslation();
  return <OrgdeskExportPdf dashboardId={dashboard.id} name={label(dashboard.name, currentLocale)} buttonSize="md" />;
}
