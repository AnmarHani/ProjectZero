/**
 * Copyright (c) 2023-present Plane Software, Inc. and contributors
 * SPDX-License-Identifier: AGPL-3.0-only
 * See the LICENSE file for details.
 */

import { Outlet } from "react-router";
import { AppHeader } from "@/components/core/app-header";
import { ContentWrapper } from "@/components/core/content-wrapper";
import { GlobalIssuesHeader } from "./header";

export default function GlobalIssuesLayout() {
  return (
    <>
      {/* PROJECTZERO-PATCH(W24) begin */}
      <AppHeader
        header={<GlobalIssuesHeader />}
        className="max-md:shrink-0"
        rowClassName="max-md:h-auto max-md:min-h-12 max-md:py-2 max-md:[&>div]:min-w-0"
      />
      {/* PROJECTZERO-PATCH(W24) end */}
      <ContentWrapper>
        <Outlet />
      </ContentWrapper>
    </>
  );
}
