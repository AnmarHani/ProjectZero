// SPDX-License-Identifier: AGPL-3.0-only

import { useFilter } from "@makeplane/propel/components/combobox";
import { ComboboxField } from "@makeplane/propel/components/combobox-field";
import { RadioGroupField, RadioGroupFieldOption } from "@makeplane/propel/components/radio-group-field";
import { useTranslation } from "@plane/i18n";
import { useTree } from "@/projectzero/places/use-tree";
import { keyOfPlace, placeChoices, placeOfKey } from "./model";
import type { TPlaceChoice } from "./model";
import type { TNamedPlace, TServiceAccountDetail, TTokenPlace } from "./types";

type Props = {
  value: TTokenPlace[] | null;
  onChange: (places: TTokenPlace[] | null) => void;
  /** Whose token it is, if not the reader's own. */
  account?: TServiceAccountDetail;
  /** Where it works now. The reader may not see all of these places. */
  kept?: TNamedPlace[] | null;
  error?: string;
};

/** Everything that the account has, or only some departments and projects. */
export function PlacesField({ value, onChange, account, kept, error }: Props) {
  const { t } = useTranslation();
  const { contains } = useFilter();
  const { tree, error: noTree } = useTree();

  const choices = tree ? placeChoices(tree, account?.access) : [];
  const known = new Set(choices.map(({ key }) => key));
  const others = (kept ?? [])
    .filter((place) => !known.has(keyOfPlace(place)))
    .map(({ kind, id, label }) => ({ key: `${kind}:${id}`, kind, label: label ?? t(`pz-tokens:hidden.${kind}`) }));

  return (
    <div className="flex flex-col gap-3">
      <RadioGroupField<"all" | "some">
        name="places"
        size="lg"
        density="comfortable"
        label={t("pz-tokens:form.places")}
        value={value ? "some" : "all"}
        onValueChange={(next) => onChange(next === "all" ? null : (value ?? []))}
      >
        <RadioGroupFieldOption
          value="all"
          label={t("pz-tokens:form.everywhere")}
          description={t(account ? "pz-tokens:form.everywhere_account" : "pz-tokens:form.everywhere_own")}
        />
        <RadioGroupFieldOption
          value="some"
          label={t("pz-tokens:form.some")}
          description={t("pz-tokens:form.some_about")}
        />
      </RadioGroupField>
      {value && (
        <ComboboxField<string, TPlaceChoice>
          multiple
          size="lg"
          aria-label={t("pz-tokens:form.choose_places")}
          placeholder={t("pz-tokens:form.choose_places")}
          items={[...choices, ...others]}
          value={value.map(keyOfPlace)}
          onValueChange={(keys) => onChange(keys.map(placeOfKey))}
          getItemValue={({ key }) => key}
          getItemLabel={({ label }) => label}
          getItemProps={({ kind, about }) => ({
            trailing: (
              <span className="max-w-32 truncate text-caption-md-regular text-tertiary">
                {about ?? t(`pz-roles:kind.${kind}`)}
              </span>
            ),
          })}
          filter={({ label, about }, query) => contains(`${label} ${about ?? ""}`, query)}
          overflowLabel={(count) => t("pz-tokens:form.more_places", { count })}
          selectAllLabel={t("pz-tokens:form.all_places")}
          empty={t(
            noTree
              ? "pz-tokens:form.no_places_loaded"
              : tree && account && choices.length === 0
                ? "pz-tokens:form.no_roles"
                : "common.search.no_matches_found"
          )}
          searchLabel={t("common.search.label")}
          error={error}
        />
      )}
    </div>
  );
}
