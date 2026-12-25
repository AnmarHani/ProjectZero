// SPDX-License-Identifier: AGPL-3.0-only

import { observer } from "mobx-react";
import Link from "next/link";
import { useTranslation } from "@plane/i18n";
import { useCommandPalette } from "@/hooks/store/use-command-palette";
import { useWorkspace } from "@/hooks/store/use-workspace";

/** From the tokens to what can be done with them. `isBeside` opens a tab of its own and leaves the window as it is. */
export const ReferenceLink = observer(function ReferenceLink({ isBeside }: { isBeside?: boolean }) {
  const { t } = useTranslation();
  const { currentWorkspace, workspaces } = useWorkspace();
  const { toggleProfileSettingsModal } = useCommandPalette();
  // The personal settings also stand at an address without an organization in it.
  const slug = (currentWorkspace ?? Object.values(workspaces ?? {})[0])?.slug;
  if (!slug) return null;
  return (
    <Link
      href={`/${slug}/settings/api-reference/`}
      {...(isBeside
        ? { target: "_blank", rel: "noreferrer" }
        : { onClick: () => toggleProfileSettingsModal({ isOpen: false }) })}
      className="rounded-sm text-accent-primary underline underline-offset-2 outline-none focus-visible:ring-2 focus-visible:ring-accent-strong"
    >
      {t("pz-api-reference:title")}
    </Link>
  );
});
