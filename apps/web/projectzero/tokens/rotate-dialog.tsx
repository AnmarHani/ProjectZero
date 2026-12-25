// SPDX-License-Identifier: AGPL-3.0-only

import { useState } from "react";
import { RadioGroupField, RadioGroupFieldOption } from "@makeplane/propel/components/radio-group-field";
import { useTranslation } from "@plane/i18n";
import { useReason } from "@/projectzero/components/reason-dialog";
import { isolated } from "@/projectzero/i18n/label";
import { tokensService } from "@/projectzero/services/tokens.service";
import { EndField } from "./end-field";
import type { TEnd } from "./end-field";
import { endOf, usualEnd } from "./model";
import type { TNewToken, TRotation, TToken } from "./types";
import { useRefusal } from "./use-refusal";
import { useTokenRules } from "./use-tokens";
import { FormWindow } from "./window";

type Props = { accountId?: string; token: TToken; onMade: (token: TNewToken) => void; onClose: () => void };

/** Another secret for the same token, and with it a new end. */
export function RotateDialog({ accountId, token, onMade, onClose }: Props) {
  const { t } = useTranslation();
  const messageOf = useRefusal();
  const { withReason, reasonDialog } = useReason();
  const { data: rules, error: noRules } = useTokenRules();
  const longest = rules?.longest_days ?? null;
  const [oldEnds, setOldEnds] = useState<TRotation["old_secret_ends"]>("in_a_day");
  const [chosenEnd, setEnd] = useState<TEnd>();
  const [wasTried, setWasTried] = useState(false);
  const [isSaving, setIsSaving] = useState(false);
  const [error, setError] = useState<string>();
  const end = chosenEnd ?? { choice: usualEnd(longest), day: "" };

  const save = async () => {
    setWasTried(true);
    const endsAt = endOf(end.choice, end.day);
    if (endsAt === undefined) return;
    setIsSaving(true);
    setError(undefined);
    try {
      const values = { old_secret_ends: token.secrets.length > 0 ? oldEnds : "now", expires_at: endsAt } as const;
      const made = await withReason((reason) => tokensService.of(accountId).rotate(token.id, { ...values, reason }));
      if (made) return onMade(made);
    } catch (refusal) {
      setError(messageOf(refusal));
    }
    setIsSaving(false);
  };

  return (
    <>
      <FormWindow
        title={t("pz-tokens:rotate.title", { name: isolated(token.name) })}
        about={t("pz-tokens:rotate.about")}
        save={t("pz-tokens:rotate.do")}
        isSaving={isSaving}
        isDisabled={!rules && !noRules}
        error={error}
        onSave={save}
        onClose={onClose}
      >
        {token.secrets.length > 0 && (
          <RadioGroupField<TRotation["old_secret_ends"]>
            name="old_secret_ends"
            size="lg"
            density="comfortable"
            label={t("pz-tokens:rotate.old")}
            value={oldEnds}
            onValueChange={setOldEnds}
          >
            {(["in_a_day", "now"] as const).map((when) => (
              <RadioGroupFieldOption
                key={when}
                value={when}
                label={t(`pz-tokens:rotate.${when}`)}
                description={t(`pz-tokens:rotate.${when}_about`)}
              />
            ))}
          </RadioGroupField>
        )}
        <EndField
          value={end}
          onChange={setEnd}
          longest={longest}
          error={wasTried && end.choice === "day" && !end.day ? t("pz-tokens:form.day_needed") : undefined}
        />
      </FormWindow>
      {reasonDialog}
    </>
  );
}
