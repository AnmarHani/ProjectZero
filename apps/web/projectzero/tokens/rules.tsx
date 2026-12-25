// SPDX-License-Identifier: AGPL-3.0-only

import { useState } from "react";
import { sortBy } from "lodash-es";
import { SelectField } from "@makeplane/propel/components/select-field";
import { Switch } from "@makeplane/propel/components/switch";
import { ConfirmDialog } from "@plane/blocks/dialog";
import { setToast } from "@plane/blocks/toast";
import { useTranslation } from "@plane/i18n";
import { SettingsControlItem } from "@/components/settings/control-item";
import type { TPzError } from "@/projectzero/services/pz-api.service";
import { tokensService } from "@/projectzero/services/tokens.service";
import type { TAffected, TTokenRules } from "./types";
import { useTokenRules } from "./use-tokens";

const ANY = "any";
const LIMITS = [7, 30, 90, 180, 365];

/** What holds for everybody's tokens. A choice is saved at once, unless it stops or shortens tokens in use. */
export function TokenRules({ onChanged }: { onChanged: () => void }) {
  const { t } = useTranslation();
  const { data: rules, mutate } = useTokenRules();
  const [question, setQuestion] = useState<{ rules: TTokenRules; affected: TAffected }>();
  const [isSaving, setIsSaving] = useState(false);
  if (!rules) return null;

  const save = async (next: TTokenRules, confirm?: boolean) => {
    setIsSaving(true);
    try {
      await mutate(tokensService.saveRules(next, confirm), { revalidate: false });
      setQuestion(undefined);
      onChanged();
    } catch (refusal) {
      const { code, message, details } = refusal as TPzError;
      if (code === "tokens_affected") setQuestion({ rules: next, affected: details as TAffected });
      else {
        setQuestion(undefined);
        setToast({ type: "error", title: t("pz-settings:not_saved"), message: message || t("pz-common:try_again") });
      }
    }
    setIsSaving(false);
  };

  const { personal_tokens: isOn, longest_days: longest } = rules;
  const limits = sortBy([...new Set([...LIMITS, ...(longest ? [longest] : [])])]);

  return (
    <div className="flex flex-col">
      <SettingsControlItem
        title={t("pz-tokens:rules.personal")}
        description={t("pz-tokens:rules.personal_about")}
        control={
          <Switch
            size="md"
            checked={isOn}
            disabled={isSaving}
            onCheckedChange={(next) => void save({ ...rules, personal_tokens: next })}
          />
        }
      />
      <SettingsControlItem
        title={t("pz-tokens:rules.agents")}
        description={t("pz-tokens:rules.agents_about")}
        control={
          <Switch
            size="md"
            checked={isOn && !!rules.agent_sign_in}
            disabled={isSaving || !isOn}
            onCheckedChange={(next) => void save({ ...rules, agent_sign_in: next })}
          />
        }
      />
      <SettingsControlItem
        title={t("pz-tokens:rules.longest")}
        description={t("pz-tokens:rules.longest_about")}
        control={
          <SelectField<string>
            aria-label={t("pz-tokens:rules.longest")}
            size="md"
            width="fit"
            options={[
              { value: ANY, label: t("pz-tokens:rules.any") },
              ...limits.map((days) => ({ value: `${days}`, label: t("pz-tokens:end.days", { days }) })),
            ]}
            value={longest ? `${longest}` : ANY}
            disabled={isSaving}
            onValueChange={(next) => next && void save({ ...rules, longest_days: next === ANY ? null : Number(next) })}
          />
        }
      />
      {question && (
        <ConfirmDialog
          isOpen
          variant="warning"
          title={t("pz-tokens:rules.confirm")}
          content={
            <span className="flex flex-col gap-2">
              {(["paused", "shortened", "ended"] as const)
                .filter((what) => question.affected[what] > 0)
                .map((what) => (
                  <span key={what}>{t(`pz-tokens:rules.${what}`, { count: question.affected[what] })}</span>
                ))}
              <span>{t("pz-tokens:rules.confirm_about")}</span>
            </span>
          }
          primaryButtonText={{ default: t("save"), loading: t("save") }}
          isSubmitting={isSaving}
          handleSubmit={() => save(question.rules, true)}
          handleClose={() => setQuestion(undefined)}
        />
      )}
    </div>
  );
}
