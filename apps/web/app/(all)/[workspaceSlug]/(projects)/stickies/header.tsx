/**
 * Copyright (c) 2023-present Plane Software, Inc. and contributors
 * SPDX-License-Identifier: AGPL-3.0-only
 * See the LICENSE file for details.
 */

import { observer } from "mobx-react";
import { useParams } from "next/navigation";
// plane imports
import { Button } from "@makeplane/propel/components/button";
import { MultipleStickyOutline } from "@makeplane/propel/icons";
import { Breadcrumbs } from "@plane/blocks/breadcrumb";
import { Header } from "@plane/blocks/layout";
import { useTranslation } from "@plane/i18n"; // PROJECTZERO-PATCH(W35)
// components
import { BreadcrumbLink } from "@/components/common/breadcrumb-link";
import { StickySearch } from "@/components/stickies/modal/search";
import { useStickyOperations } from "@/components/stickies/sticky/use-operations";
// hooks
import { useSticky } from "@/hooks/use-stickies";
import { FloatingStickiesLine } from "@/projectzero/stickies/list-parts"; // PROJECTZERO-PATCH(W35)

export const WorkspaceStickyHeader = observer(function WorkspaceStickyHeader() {
  const { workspaceSlug } = useParams();
  const { t } = useTranslation(); // PROJECTZERO-PATCH(W35)
  // hooks
  const { creatingSticky, toggleShowNewSticky } = useSticky();
  const { stickyOperations } = useStickyOperations({ workspaceSlug: workspaceSlug?.toString() });

  return (
    <>
      <Header>
        {/* PROJECTZERO-PATCH(W35) */}
        <Header.LeftItem className="flex-nowrap">
          <div className="flex items-center gap-2.5">
            <Breadcrumbs>
              <Breadcrumbs.Item
                component={
                  <BreadcrumbLink
                    label={t("sidebar.stickies")}
                    icon={<MultipleStickyOutline className="size-4 text-tertiary" />}
                  />
                }
              />
            </Breadcrumbs>
          </div>
          <FloatingStickiesLine slug={workspaceSlug?.toString() ?? ""} /> {/* PROJECTZERO-PATCH(W35) */}
        </Header.LeftItem>

        <Header.RightItem>
          <StickySearch />
          <Button
            variant="primary"
            size="md"
            stretch="auto"
            label={t("stickies.add")} // PROJECTZERO-PATCH(W35)
            onClick={() => {
              toggleShowNewSticky(true);
              stickyOperations.create();
            }}
            loading={creatingSticky}
          />
        </Header.RightItem>
      </Header>
    </>
  );
});
