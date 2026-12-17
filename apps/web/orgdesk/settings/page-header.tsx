// SPDX-License-Identifier: AGPL-3.0-only

import { WORKSPACE_SETTINGS } from "@plane/constants";
import { Breadcrumbs } from "@plane/blocks/breadcrumb";
import { useTranslation } from "@plane/i18n";
import type { TOrgdeskSettingsPage } from "@plane/types";
import { SettingsPageHeader } from "@/components/settings/page-header";
import { ORGDESK_SETTINGS_ICONS } from "./pages";

/** The bar at the top of a settings page, as Plane's own pages have it. */
export function OrgdeskSettingsHeader({ page }: { page: TOrgdeskSettingsPage }) {
  const { t } = useTranslation();
  const Icon = ORGDESK_SETTINGS_ICONS[page];
  return (
    <SettingsPageHeader
      leftItem={
        <Breadcrumbs>
          <Breadcrumbs.Item
            component={
              <Breadcrumbs.ItemWrapper type="text">
                <Breadcrumbs.Icon>
                  <Icon className="size-4 text-tertiary" />
                </Breadcrumbs.Icon>
                {/* Plane's own label is cut off at 150 pixels. */}
                <span className="truncate">{t(WORKSPACE_SETTINGS[page].i18n_label)}</span>
              </Breadcrumbs.ItemWrapper>
            }
          />
        </Breadcrumbs>
      }
    />
  );
}
