// SPDX-License-Identifier: AGPL-3.0-only

import { useState } from "react";
import { InputField } from "@makeplane/propel/components/input-field";
import { EmptyStateCompact } from "@plane/blocks/empty-state";
import { Loader } from "@plane/blocks/skeleton";
import { useTranslation } from "@plane/i18n";
import { useReason } from "@/projectzero/components/reason-dialog";
import { tokensService } from "@/projectzero/services/tokens.service";
import { AreasField } from "./areas-field";
import { EndField } from "./end-field";
import type { TEnd } from "./end-field";
import { areasFor, endOf, placeOfKey, keyOfPlace, usualEnd } from "./model";
import { PlacesField } from "./places-field";
import type { TNewToken, TServiceAccountDetail, TToken, TTokenPlace } from "./types";
import { useRefusal } from "./use-refusal";
import { useAreas, useTokenRules } from "./use-tokens";
import { FormWindow } from "./window";

type Props = {
  /** Whose token it is, if not the reader's own. */
  account?: TServiceAccountDetail;
  /** The one that changes. Without it, a new one is made. */
  token?: TToken;
  onMade: (token: TNewToken) => void;
  onChanged: () => void;
  onClose: () => void;
};

/** A new token, or what a token may do and where. */
export function TokenDialog({ account, token, onMade, onChanged, onClose }: Props) {
  const { t } = useTranslation();
  const messageOf = useRefusal();
  const { withReason, reasonDialog } = useReason();
  const areas = useAreas();
  const rules = useTokenRules();
  const longest = rules.data?.longest_days ?? null;
  const [name, setName] = useState(token?.name ?? "");
  const [chosenEnd, setEnd] = useState<TEnd>();
  const [allowed, setAllowed] = useState(token?.areas ?? {});
  const [places, setPlaces] = useState<TTokenPlace[] | null>(
    token?.places?.map((place) => placeOfKey(keyOfPlace(place))) ?? null
  );
  const [wasTried, setWasTried] = useState(false);
  const [isSaving, setIsSaving] = useState(false);
  const [error, setError] = useState<string>();

  const failed = areas.error || (!token && rules.error);
  const isReady = areas.data && (token || rules.data);
  const end = chosenEnd ?? { choice: usualEnd(longest), day: "" };
  const problems = {
    name: !name.trim() && t("pz-tokens:form.name_needed"),
    end: !token && end.choice === "day" && !end.day && t("pz-tokens:form.day_needed"),
    places: places?.length === 0 && t("pz-tokens:form.places_needed"),
    areas: Object.keys(allowed).length === 0 && t("pz-tokens:form.areas_needed"),
  };
  const problemOf = (field: keyof typeof problems) => (wasTried && problems[field]) || undefined;

  const save = async () => {
    setWasTried(true);
    setError(undefined);
    if (Object.values(problems).some(Boolean)) return;
    setIsSaving(true);
    const values = { name: name.trim(), areas: allowed, places };
    const tokens = tokensService.of(account?.id);
    try {
      if (token) {
        if (await withReason((reason) => tokens.change(token.id, { ...values, reason }))) return onChanged();
      } else {
        const expires_at = endOf(end.choice, end.day) ?? null;
        const made = await withReason((reason) => tokens.make({ ...values, expires_at, reason }));
        if (made) return onMade(made);
      }
    } catch (refusal) {
      setError(messageOf(refusal));
    }
    setIsSaving(false);
  };

  return (
    <>
      <FormWindow
        title={token ? t("pz-tokens:change.title") : t("pz-tokens:new")}
        about={token && !token.program ? t("pz-tokens:change.about") : undefined}
        save={token ? t("save") : t("pz-tokens:make")}
        isSaving={isSaving}
        isDisabled={!isReady}
        error={
          error ?? (wasTried && Object.values(problems).some(Boolean) ? t("pz-tokens:form.incomplete") : undefined)
        }
        onSave={save}
        onClose={onClose}
      >
        {isReady && areas.data ? (
          <>
            <InputField
              size="lg"
              orientation="vertical"
              dir="auto"
              label={t("name")}
              hint={t("pz-tokens:form.name_hint")}
              maxLength={100}
              value={name}
              onChange={(event) => setName(event.target.value)}
              error={problemOf("name")}
              // The window opens to be typed in.
              // oxlint-disable-next-line jsx-a11y/no-autofocus
              autoFocus
            />
            {!token && <EndField value={end} onChange={setEnd} longest={longest} error={problemOf("end")} />}
            <PlacesField
              value={places}
              onChange={setPlaces}
              account={account}
              kept={token?.places}
              error={problemOf("places")}
            />
            <AreasField
              offered={areasFor(areas.data, !!account)}
              value={allowed}
              onChange={setAllowed}
              error={problemOf("areas")}
            />
          </>
        ) : failed ? (
          <EmptyStateCompact
            assetKey="unknown"
            title={t("pz-tokens:form.could_not_load")}
            rootClassName="mx-auto py-8"
            actions={[
              {
                label: t("common.retry"),
                variant: "secondary",
                onClick: () => {
                  void areas.mutate();
                  void rules.mutate();
                },
              },
            ]}
          />
        ) : (
          <Loader className="flex flex-col gap-4">
            <Loader.Item height="60px" />
            <Loader.Item height="60px" />
            <Loader.Item height="240px" />
          </Loader>
        )}
      </FormWindow>
      {reasonDialog}
    </>
  );
}
