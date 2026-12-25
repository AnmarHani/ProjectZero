// SPDX-License-Identifier: AGPL-3.0-only

import { Command } from "cmdk";
import { observer } from "mobx-react";
import { AiStar1Outline } from "@makeplane/propel/icons";
import { useTranslation } from "@plane/i18n";
import type { TPowerKCommandConfig } from "@/components/power-k/core/types";
import { PowerKModalCommandItem } from "@/components/power-k/ui/modal/command-item";
import { useInstance } from "@/hooks/store/use-instance";
import { useProjectZero } from "@/projectzero/store/use-projectzero";

/** "Ask the assistant" in Plane's command menu, with the keys O then A. They close the panel too. */
export const useAssistantCommands = (): TPowerKCommandConfig[] => {
  const { assistant } = useProjectZero();
  const { config } = useInstance();
  const isOn = () => !!config?.has_llm_configured;
  return [
    {
      id: "ask_assistant",
      type: "action",
      group: "general",
      i18n_title: "pz-assistant:ask",
      icon: AiStar1Outline,
      keySequence: "oa",
      action: assistant.toggle,
      isEnabled: isOn,
      isVisible: isOn,
      closeOnSelect: true,
    },
  ];
};

/** The last row of the command menu: what was typed there, as a sentence for the assistant. */
export const AskAssistantRow = observer(function AskAssistantRow({
  text,
  closeMenu,
}: {
  text: string;
  closeMenu: () => void;
}) {
  const { assistant } = useProjectZero();
  const { config } = useInstance();
  const { t } = useTranslation();
  const sentence = text.trim();
  if (!sentence || !config?.has_llm_configured) return null;
  return (
    <Command.Group>
      <PowerKModalCommandItem
        icon={AiStar1Outline}
        value={`ask-assistant-${text}`}
        label={t("pz-assistant:ask_for", { text: sentence })}
        onSelect={() => {
          closeMenu();
          assistant.show();
          assistant.ask(sentence);
        }}
      />
    </Command.Group>
  );
});
