// SPDX-License-Identifier: AGPL-3.0-only

import { useParams } from "next/navigation";
import { WORKSPACE_SETTINGS } from "@plane/constants";
import { Breadcrumbs } from "@plane/blocks/breadcrumb";
import { useTranslation } from "@plane/i18n";
import type { TProjectZeroSettingsPage } from "@plane/types";
import { BreadcrumbLink } from "@/components/common/breadcrumb-link";
import { SettingsPageHeader } from "@/components/settings/page-header";
import { PROJECTZERO_SETTINGS_ICONS } from "./pages";

type Props = {
  page: TProjectZeroSettingsPage;
  /** On a page under it, such as one department's: its name, after a link back to the page. */
  current?: string;
};

/** The bar at the top of a settings page, as Plane's own pages have it. */
export function ProjectZeroSettingsHeader({ page, current }: Props) {
  const { t } = useTranslation();
  const { workspaceSlug } = useParams();
  const Icon = PROJECTZERO_SETTINGS_ICONS[page];
  const label = t(WORKSPACE_SETTINGS[page].i18n_label);
  return (
    <SettingsPageHeader
      leftItem={
        <Breadcrumbs>
          <Breadcrumbs.Item
            component={
              current === undefined ? (
                <Breadcrumbs.ItemWrapper type="text">
                  <Breadcrumbs.Icon>
                    <Icon className="size-4 text-tertiary" />
                  </Breadcrumbs.Icon>
                  {/* Plane's own label is cut off at 150 pixels. */}
                  <span className="truncate">{label}</span>
                </Breadcrumbs.ItemWrapper>
              ) : (
                <BreadcrumbLink
                  label={label}
                  href={`/${workspaceSlug?.toString()}/settings/${page}`}
                  icon={<Icon className="size-4 text-tertiary" />}
                />
              )
            }
          />
          {current !== undefined && <Breadcrumbs.Item component={<BreadcrumbLink label={current} isLast />} />}
        </Breadcrumbs>
      }
    />
  );
}
