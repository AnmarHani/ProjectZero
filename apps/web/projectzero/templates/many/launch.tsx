// Copyright (c) 2023-present Plane Software, Inc. and contributors
// SPDX-License-Identifier: AGPL-3.0-only
// See the LICENSE file for details.

import { useSyncExternalStore } from "react";
import { useNavigate, useParams } from "react-router";
import { Button } from "@makeplane/propel/components/button";
import { useTranslation } from "@plane/i18n";
import { useProjectZero } from "@/projectzero/store/use-projectzero";
import type { TUse } from "../../services/template.service";

const wide = () => window.matchMedia("(min-width: 768px)").matches;
function subscribe(listener: () => void) {
  const query = window.matchMedia("(min-width: 768px)");
  query.addEventListener("change", listener);
  return () => query.removeEventListener("change", listener);
}
export const useWideScreen = () => useSyncExternalStore(subscribe, wide, () => false);

export function ManyButton({
  id,
  body,
  disabled,
  onClose,
}: {
  id: string;
  body?: TUse;
  disabled?: boolean;
  onClose: () => void;
}) {
  const { t } = useTranslation();
  const { workspaceSlug } = useParams();
  const { templateRuns } = useProjectZero();
  const navigate = useNavigate();
  const wideScreen = useWideScreen();
  if (!wideScreen) return null;
  return (
    <Button
      variant="secondary"
      size="md"
      stretch="auto"
      disabled={disabled}
      label={t("pz-templates:many.action")}
      onClick={() => {
        templateRuns.opening = body ? { id, body } : undefined;
        onClose();
        void navigate(`/${workspaceSlug}/templates/${id}/many`);
      }}
    />
  );
}
