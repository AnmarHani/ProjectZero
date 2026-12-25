// SPDX-License-Identifier: AGPL-3.0-only

import { useState } from "react";
import { observer } from "mobx-react";
import { Button } from "@makeplane/propel/components/button";
import { useTranslation } from "@plane/i18n";
import { EIssuesStoreType } from "@plane/types";
import { CreateUpdateIssueModal } from "@/components/issues/issue-modal/modal";
import { useProject } from "@/hooks/store/use-project";

/** Plane's button of its Drafts page. A draft belongs to a project. */
export const DraftButton = observer(function DraftButton() {
  const { t } = useTranslation();
  const { joinedProjectIds } = useProject();
  const [isOpen, setIsOpen] = useState(false);
  if (joinedProjectIds.length === 0) return null;
  return (
    <>
      <CreateUpdateIssueModal
        isOpen={isOpen}
        storeType={EIssuesStoreType.WORKSPACE_DRAFT}
        onClose={() => setIsOpen(false)}
        isDraft
      />
      <Button
        variant="secondary"
        size="md"
        stretch="auto"
        label={t("workspace_draft_issues.draft_an_issue")}
        onClick={() => setIsOpen(true)}
      />
    </>
  );
});
