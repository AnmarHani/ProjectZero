// SPDX-License-Identifier: AGPL-3.0-only

import { useState } from "react";
import useSWR from "swr";
import { Select } from "@plane/blocks/select";
import { useTranslation } from "@plane/i18n";
import { accessService } from "@/orgdesk/services/access.service";
import type { TPlaceOption } from "@/orgdesk/services/access.service";
import { PlaceAccess } from "./place-access";

const keyOf = ({ kind, id }: TPlaceOption) => `${kind}:${id ?? ""}`;

/** The roles in any place, also in a project that the reader cannot open: somebody has to be able to give it a
 * manager after the last one has left. It shows who has access and nothing of what is in there. */
export function WhoHasAccess() {
  const { t } = useTranslation();
  const { data } = useSWR("od-places", accessService.places);
  const places: TPlaceOption[] = [{ kind: "organization", label: t("od-roles:organization") }, ...(data ?? [])];
  const [chosen, setChosen] = useState(keyOf(places[0]));
  const place = places.find((each) => keyOf(each) === chosen) ?? places[0];

  return (
    <div className="flex flex-col gap-4">
      <p className="text-body-xs-regular text-tertiary">{t("od-roles:about_access")}</p>
      <PlaceAccess
        key={chosen}
        place={place}
        heading={
          <div className="w-72">
            <Select<TPlaceOption>
              getValues={() => places}
              value={place}
              onChange={(key) => key && setChosen(key)}
              getOptionValue={keyOf}
              getOptionLabel={({ label }) => label}
              getOptionTrailing={({ kind }) =>
                kind === "organization" ? undefined : (
                  <span className="text-caption-md-regular text-tertiary">{t(`od-roles:kind.${kind}`)}</span>
                )
              }
              placeholder={t("od-roles:place")}
              searchPlaceholder={t("search")}
              emptyMessage={t("no_matching_results")}
              pinSelected={false}
              contentSizing="anchor"
            >
              <Select.Trigger<TPlaceOption>
                variant="select-md"
                className="w-full"
                aria-label={`${t("od-roles:place")}: ${place.label}`}
              >
                <span className="min-w-0 grow truncate text-start">
                  <bdi>{place.label}</bdi>
                </span>
              </Select.Trigger>
            </Select>
          </div>
        }
      />
    </div>
  );
}
