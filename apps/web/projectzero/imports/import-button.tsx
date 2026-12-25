// SPDX-License-Identifier: AGPL-3.0-only

import { useState } from "react";
import { useSearchParams } from "react-router";
import { ImportsOutline } from "@makeplane/propel/icons";
import { useTranslation } from "@plane/i18n";
import { HeaderButton } from "@/projectzero/header-button";
import { ImportWindow } from "./import-window";

/** The name of the import in the address, as the notice at its end opens it. */
const ASKED = "import";

/** "Import" beside "Export" in the header of a project's work items, for whoever may add some. */
export function ProjectZeroImportWorkItems({ projectId, canImport }: { projectId: string; canImport: boolean }) {
  const { t } = useTranslation();
  const [params, setParams] = useSearchParams();
  const [isOpen, setIsOpen] = useState(false);
  const asked = params.get(ASKED);
  if (!canImport) return null;

  const close = () => {
    setIsOpen(false);
    if (!asked) return;
    const rest = new URLSearchParams(params);
    rest.delete(ASKED);
    setParams(rest, { replace: true });
  };

  return (
    <>
      <HeaderButton icon={ImportsOutline} label={t("pz-imports:import")} onClick={() => setIsOpen(true)} />
      {(isOpen || asked) && <ImportWindow key={asked} projectId={projectId} opened={asked} onClose={close} />}
    </>
  );
}
