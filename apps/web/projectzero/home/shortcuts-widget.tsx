// SPDX-License-Identifier: AGPL-3.0-only

import useSWR from "swr";
import { useTranslation } from "@plane/i18n";
import { LinkItemBlock } from "@/components/home/widgets/links/link-item-block";
import { brandingService } from "@/projectzero/services/branding.service";
import { Panel } from "@/projectzero/your-work/panel";

/** The links org admins put on everyone's overview, drawn as Plane's quick links are. */
export function ShortcutsWidget() {
  const { t } = useTranslation();
  const { data } = useSWR("pz-home-shortcuts", brandingService.shortcuts);
  if (!data?.results.length) return null;

  return (
    <Panel title={t("pz-branding:home_shortcuts")}>
      {data.results.map(({ title, url }) => (
        <LinkItemBlock
          key={url + title}
          title={title}
          url={url}
          onClick={() => window.open(url, "_blank", "noopener,noreferrer")}
        />
      ))}
    </Panel>
  );
}
