/**
 * Copyright (c) 2023-present Plane Software, Inc. and contributors
 * SPDX-License-Identifier: AGPL-3.0-only
 * See the LICENSE file for details.
 */

import React from "react";
import { observer } from "mobx-react";
import { useTranslation } from "@plane/i18n"; // PROJECTZERO-PATCH(W95)
// types
import type { TIssue } from "@plane/types";
import { Row } from "@plane/blocks/layout";

type Props = {
  issue: TIssue;
};

export const SpreadsheetAttachmentColumn = observer(function SpreadsheetAttachmentColumn(props: Props) {
  const { issue } = props;
  const { t } = useTranslation(); // PROJECTZERO-PATCH(W95)

  return (
    <Row className="flex h-11 w-full items-center border-b-[0.5px] border-subtle py-1 group-[.selected-issue-row]:bg-accent-primary/5 hover:bg-layer-transparent-hover group-[.selected-issue-row]:hover:bg-accent-primary/10">
      {t("pz-screens:counts.attachments", { count: issue?.attachment_count ?? 0 })} {/* PROJECTZERO-PATCH(W95) */}
    </Row>
  );
});
