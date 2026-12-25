/**
 * Copyright (c) 2023-present Plane Software, Inc. and contributors
 * SPDX-License-Identifier: AGPL-3.0-only
 * See the LICENSE file for details.
 */

import { useCallback } from "react";
import { observer } from "mobx-react";
import useSWR from "swr";

import { useTranslation } from "@plane/i18n";
import { Button } from "@makeplane/propel/components/button";
import { AddOutline } from "@makeplane/propel/icons";
import type { THomeWidgetProps } from "@plane/types";
import { useHome } from "@/hooks/store/use-home";
// PROJECTZERO-PATCH(W30) begin
import { useUser } from "@/hooks/store/user";
import { Panel, PanelError } from "@/projectzero/your-work/panel";
// PROJECTZERO-PATCH(W30) end
import { LinkCreateUpdateModal } from "./create-update-link-modal";
import { ProjectLinkList } from "./links";
import { useLinks } from "./use-links";

export const DashboardQuickLinks = observer(function DashboardQuickLinks(props: THomeWidgetProps) {
  const { workspaceSlug } = props;
  const { linkOperations } = useLinks(workspaceSlug);
  const {
    quickLinks: { isLinkModalOpen, toggleLinkModal, linkData, setLinkData, fetchLinks, getLinksByWorkspaceId },
  } = useHome();
  const { t } = useTranslation();
  const { data: currentUser } = useUser(); // PROJECTZERO-PATCH(W30)

  const handleCreateLinkModal = useCallback(() => {
    toggleLinkModal(true);
    setLinkData(undefined);
  }, [toggleLinkModal, setLinkData]);

  // PROJECTZERO-PATCH(W30): for the error state
  const { isLoading, mutate } = useSWR(
    workspaceSlug ? `HOME_LINKS_${workspaceSlug}_${currentUser?.id}` : null, // PROJECTZERO-PATCH(W30): they are personal
    workspaceSlug ? () => fetchLinks(workspaceSlug.toString()) : null,
    {
      revalidateIfStale: false,
      revalidateOnFocus: false,
      revalidateOnReconnect: false,
    }
  );
  return (
    <>
      <LinkCreateUpdateModal
        isModalOpen={isLinkModalOpen}
        handleOnClose={() => toggleLinkModal(false)}
        linkOperations={linkOperations}
        preloadedData={linkData}
      />
      {/* PROJECTZERO-PATCH(W30) begin: a part of the overview of "Your work" */}
      <Panel
        title={t("pz-your-work:links.title")}
        action={
          <Button
            variant="secondary"
            size="sm"
            stretch="auto"
            type="button"
            icon={<AddOutline />}
            label={t("home.quick_links.add")}
            onClick={handleCreateLinkModal}
          />
        }
      >
        {!isLoading && !getLinksByWorkspaceId(workspaceSlug) ? (
          <PanelError text={t("pz-your-work:links.could_not_load")} retry={mutate} />
        ) : (
          <ProjectLinkList workspaceSlug={workspaceSlug} linkOperations={linkOperations} />
        )}
      </Panel>
      {/* PROJECTZERO-PATCH(W30) end */}
    </>
  );
});
