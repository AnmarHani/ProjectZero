/**
 * Copyright (c) 2023-present Plane Software, Inc. and contributors
 * SPDX-License-Identifier: AGPL-3.0-only
 * See the LICENSE file for details.
 */

// PROJECTZERO-PATCH(W73) begin: the question mark opens our help beside the page, in place of a menu
import { useState } from "react";
import { observer } from "mobx-react";
import { useParams } from "next/navigation";
import { HelpOutline } from "@makeplane/propel/icons";
import { useTranslation } from "@plane/i18n";
// ui
import { Tooltip } from "@makeplane/propel/components/tooltip";
import { IconButton } from "@makeplane/propel/elements/icon-button";
import { AboutDialog } from "@/projectzero/help/about-dialog";
import { HelpPanel } from "@/projectzero/help/help-panel";
import { useProjectZero } from "@/projectzero/store/use-projectzero";

export const HelpMenuRoot = observer(function HelpMenuRoot() {
  // store hooks
  const { t } = useTranslation();
  const { workspaceSlug } = useParams();
  const { help } = useProjectZero();
  const [isAboutOpen, setIsAboutOpen] = useState(false);

  return (
    <>
      <Tooltip label={t("power_k.group_titles.help")} side="bottom">
        <IconButton
          variant="ghost"
          size="md"
          aria-label={t("power_k.group_titles.help")}
          aria-expanded={help.isOpen}
          onClick={() => (help.isOpen ? help.close() : help.open())}
        >
          <HelpOutline className="size-4.5" />
        </IconButton>
      </Tooltip>
      {workspaceSlug && <HelpPanel slug={workspaceSlug.toString()} onAbout={() => setIsAboutOpen(true)} />}
      <AboutDialog isOpen={isAboutOpen} onClose={() => setIsAboutOpen(false)} />
    </>
  );
});
// PROJECTZERO-PATCH(W73) end
