// Copyright (c) 2023-present Plane Software, Inc. and contributors
// SPDX-License-Identifier: AGPL-3.0-only
// See the LICENSE file for details.

import { lazy, Suspense, useState } from "react";
import { observer } from "mobx-react";
import useSWR from "swr";
import { Button } from "@makeplane/propel/components/button";
import { Icon } from "@makeplane/propel/components/icon";
import { AiStar1Outline } from "@makeplane/propel/icons";
import { useTranslation } from "@plane/i18n";
import { useUser } from "@/hooks/store/user";
import { dashboardService } from "./dashboard.service";
import { useDashboardEditor } from "./editor/context";
import type { TDashboard } from "./types";

const DraftDialog = lazy(() => import("./ai-draft-dialog"));

export type TBuilderTarget =
  | { dashboard: TDashboard; workspaceSlug?: never; project?: never }
  | { workspaceSlug: string; project: string | null; dashboard?: never };

/** Whether widgets can be described in words here: only once someone connected a model and turned it on. */
export function useAiDraft() {
  const { data: user } = useUser();
  const { data, error, mutate } = useSWR(user && ["pz-dashboard-ai", user.id], dashboardService.draftStatus, {
    shouldRetryOnError: false,
    revalidateOnFocus: true,
  });
  return { isOn: !!user && !!data?.enabled && !error, checkStatus: () => void mutate() };
}

/** Writes widgets from a description, and shows them before anything is saved. */
export const AiDraft = observer(function AiDraft({ target, onClose }: { target: TBuilderTarget; onClose: () => void }) {
  const { t } = useTranslation();
  const { checkStatus } = useAiDraft();
  return (
    <Suspense fallback={null}>
      <DraftDialog
        target={target}
        heading={t(target.dashboard ? "pz-dashboards:ai.add" : "pz-dashboards:ai.build")}
        onClose={onClose}
        checkStatus={checkStatus}
      />
    </Suspense>
  );
});

export const AiDraftButton = observer(function AiDraftButton({ dashboard }: { dashboard: TDashboard }) {
  const { t } = useTranslation();
  const editor = useDashboardEditor();
  const { isOn } = useAiDraft();
  const [openFor, setOpenFor] = useState<string>();
  if (!isOn || !dashboard.can_edit) return null;
  return (
    <>
      <Button
        variant="secondary"
        size="md"
        stretch="auto"
        icon={<Icon icon={AiStar1Outline} />}
        label={t("pz-dashboards:ai.describe")}
        disabled={editor?.isEditorOpen}
        aria-haspopup="dialog"
        onClick={() => setOpenFor(dashboard.id)}
      />
      {openFor === dashboard.id && <AiDraft target={{ dashboard }} onClose={() => setOpenFor(undefined)} />}
    </>
  );
});
