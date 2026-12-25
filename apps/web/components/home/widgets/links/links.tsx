/**
 * Copyright (c) 2023-present Plane Software, Inc. and contributors
 * SPDX-License-Identifier: AGPL-3.0-only
 * See the LICENSE file for details.
 */

import { observer } from "mobx-react";
import { cn } from "@plane/utils"; // PROJECTZERO-PATCH(W30)
// computed
import { ContentOverflowWrapper } from "@/components/core/content-overflow-HOC";
import { useHome } from "@/hooks/store/use-home";
import { LinksEmptyState } from "../empty-states/links";
import { EWidgetKeys, WidgetLoader } from "../loaders";
import { ProjectLinkDetail } from "./link-detail";
import type { TLinkOperations } from "./use-links";

const SHOWN = 5; // PROJECTZERO-PATCH(W30)

export type TLinkOperationsModal = Exclude<TLinkOperations, "create">;

export type TProjectLinkList = {
  linkOperations: TLinkOperationsModal;
  workspaceSlug: string;
};

export const ProjectLinkList = observer(function ProjectLinkList(props: TProjectLinkList) {
  // props
  const { linkOperations, workspaceSlug } = props;
  // hooks
  const {
    quickLinks: { getLinksByWorkspaceId },
  } = useHome();

  const links = getLinksByWorkspaceId(workspaceSlug);

  if (links === undefined) return <WidgetLoader widgetKey={EWidgetKeys.QUICK_LINKS} />;

  if (links.length === 0) return <LinksEmptyState />;

  return (
    <div className="relative w-full">
      <ContentOverflowWrapper
        maxHeight={SHOWN * 44} // PROJECTZERO-PATCH(W30)
        containerClassName="box-border flex flex-col" // PROJECTZERO-PATCH(W30)
        fallback={<></>}
        buttonClassName="bg-layer-2 py-2" // PROJECTZERO-PATCH(W30)
      >
        {/* PROJECTZERO-PATCH(W30): rows, because the column is narrow, and room for "Show less" under them */}
        <div className={cn("flex w-full flex-col", links.length > SHOWN && "pb-9")}>
          {links.map((linkId) => (
            <ProjectLinkDetail key={linkId} linkId={linkId} linkOperations={linkOperations} />
          ))}
        </div>
      </ContentOverflowWrapper>
    </div>
  );
});
