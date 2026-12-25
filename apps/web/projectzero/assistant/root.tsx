// SPDX-License-Identifier: AGPL-3.0-only

import { useEffect } from "react";
import { observer } from "mobx-react";
import { createPortal } from "react-dom";
import { dismissToast, setToast } from "@plane/blocks/toast";
import { useTranslation } from "@plane/i18n";
import { useInstance } from "@/hooks/store/use-instance";
import { useUser } from "@/hooks/store/user";
import { useProjectZero } from "@/projectzero/store/use-projectzero";
import { AssistantLauncher } from "./launcher";
import { AssistantPanel } from "./panel";
import { PlanWindow } from "./plan-window";

const TOAST = "pz-assistant";

/** The assistant on every page behind sign-in: its button, its panel, and a toast for an answer that came meanwhile. */
export const ProjectZeroAssistantRoot = observer(function ProjectZeroAssistantRoot() {
  const { assistant } = useProjectZero();
  const { config } = useInstance();
  const { data: user } = useUser();
  const { t } = useTranslation();
  const { open, isNews, status, last } = assistant;
  const steps = last?.answer.plan?.steps.length ?? 0;

  useEffect(() => assistant.belongsTo(user?.id), [assistant, user?.id]);

  useEffect(() => {
    if (open) dismissToast(TOAST);
    if (!isNews || status !== "ready") return;
    setToast({
      id: TOAST,
      type: "success",
      title: steps ? t("pz-assistant:toast.plan", { count: steps }) : t("pz-assistant:toast.answer"),
      message: steps ? t("pz-assistant:toast.plan_text") : undefined,
      actionItems: [{ label: t("pz-assistant:toast.open"), onClick: assistant.show, primary: true }],
    });
    // eslint-disable-next-line react-hooks/exhaustive-deps -- one toast for each answer
  }, [open, isNews]);

  if (!config?.has_llm_configured) return null;
  return createPortal(
    <>
      {/* Every window opens after it in the page, so it lies above. */}
      <div className="assistant-corner fixed end-4 z-50">
        <AssistantLauncher />
      </div>
      <AssistantPanel />
      <PlanWindow />
    </>,
    document.body
  );
});
