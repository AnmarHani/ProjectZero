// SPDX-License-Identifier: AGPL-3.0-only

import useSWR from "swr";
import { useTranslation } from "@plane/i18n";
import { LinkItemBlock } from "@/components/home/widgets/links/link-item-block";
import { brandingService } from "@/orgdesk/services/branding.service";

/** The links org admins put on everyone's Home, drawn as Plane's quick links are. */
export function ShortcutsWidget() {
  const { t } = useTranslation();
  const { data } = useSWR("od-home-shortcuts", brandingService.shortcuts);
  if (!data?.results.length) return null;

  return (
    <div className="flex flex-col gap-3">
      <h2 className="text-body-sm-semibold text-tertiary">{t("od-branding:home_shortcuts")}</h2>
      <div className="grid w-full grid-cols-1 gap-3 sm:grid-cols-2 lg:grid-cols-3">
        {data.results.map(({ title, url }) => (
          <LinkItemBlock
            key={url + title}
            title={title}
            url={url}
            onClick={() => window.open(url, "_blank", "noopener,noreferrer")}
          />
        ))}
      </div>
    </div>
  );
}
