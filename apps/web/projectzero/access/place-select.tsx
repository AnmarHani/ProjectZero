// SPDX-License-Identifier: AGPL-3.0-only

import useSWR from "swr";
import { Select } from "@plane/blocks/select";
import { useTranslation } from "@plane/i18n";
import { accessService } from "@/projectzero/services/access.service";
import type { TPlaceOption } from "@/projectzero/services/access.service";

type Props = {
  value: TPlaceOption | null;
  onChange: (place: TPlaceOption) => void;
};

const keyOf = ({ kind, id }: TPlaceOption) => `${kind}:${id ?? ""}`;

/** The organization, or a department or project in which the reader decides about access. */
export function PlaceSelect({ value, onChange }: Props) {
  const { t } = useTranslation();
  const { data } = useSWR("pz-places", accessService.places);
  const places: TPlaceOption[] = [{ kind: "organization", label: t("pz-roles:organization") }, ...(data ?? [])];

  return (
    <Select<TPlaceOption>
      getValues={() => places}
      value={value}
      onChange={(key) => {
        const place = places.find((each) => keyOf(each) === key);
        if (place) onChange(place);
      }}
      getOptionValue={keyOf}
      getOptionLabel={({ label }) => label}
      getOptionTrailing={({ kind }) =>
        kind === "organization" ? undefined : (
          <span className="text-caption-md-regular text-tertiary">{t(`pz-roles:kind.${kind}`)}</span>
        )
      }
      placeholder={t("pz-roles:place")}
      searchPlaceholder={t("search")}
      emptyMessage={t("no_matching_results")}
      pinSelected={false}
      contentSizing="anchor"
    >
      <Select.Trigger<TPlaceOption>
        variant="select-md"
        className="w-full"
        aria-label={value ? `${t("pz-roles:place")}: ${value.label}` : t("pz-roles:place")}
      >
        <span className="min-w-0 grow truncate text-start">
          <bdi>{value?.label ?? t("pz-roles:place")}</bdi>
        </span>
      </Select.Trigger>
    </Select>
  );
}
