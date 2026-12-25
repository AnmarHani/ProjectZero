// Copyright (c) 2023-present Plane Software, Inc. and contributors
// SPDX-License-Identifier: AGPL-3.0-only
// See the LICENSE file for details.

import { useTranslation } from "@plane/i18n";
import { ListLoaderItemRow } from "@/components/ui/loader/layouts/list-layout-loader";
import { Panel, PanelError, PanelText, SeeAll } from "@/projectzero/your-work/panel";
import { useWorkTabs } from "@/projectzero/your-work/use-work-tabs";
import { overviewRows } from "./commands";
import { TeamItem } from "./my-teams-tab";
import { useMyTeams } from "./use-teams";

export function MyTeamsBlock({ root }: { root: string }) {
  const { t } = useTranslation();
  const { myTeams } = useWorkTabs();
  const { data, error, mutate } = useMyTeams(!!myTeams);
  if (!myTeams) return null;
  const title = t("pz-team-work:tab");
  const content = () => {
    if (error) return <PanelError text={t("pz-team-work:failed")} retry={mutate} />;
    if (!data) return <ListLoaderItemRow defaultPropertyCount={2} />;
    if (!data.length) return <PanelText>{t("pz-team-work:empty")}</PanelText>;
    return overviewRows(data).map((item) => <TeamItem key={item.id} item={item} team={item.team} />);
  };
  return (
    <Panel title={title} count={myTeams.count ?? 0} action={<SeeAll href={`${root}/my-teams/`} of={title} />}>
      {content()}
    </Panel>
  );
}
