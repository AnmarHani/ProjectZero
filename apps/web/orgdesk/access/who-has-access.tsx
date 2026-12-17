// SPDX-License-Identifier: AGPL-3.0-only

import { useState } from "react";
import { useTranslation } from "@plane/i18n";
import type { TPlaceOption } from "@/orgdesk/services/access.service";
import { PlaceAccess } from "./place-access";
import { PlaceSelect } from "./place-select";

/** The roles in any place, also in a project that the reader cannot open: somebody has to be able to give it a
 * manager after the last one has left. It shows who has access and nothing of what is in there. */
export function WhoHasAccess() {
  const { t } = useTranslation();
  const [place, setPlace] = useState<TPlaceOption>({ kind: "organization", label: t("od-roles:organization") });

  return (
    <div className="flex flex-col gap-4">
      <p className="text-body-xs-regular text-tertiary">{t("od-roles:about_access")}</p>
      <PlaceAccess
        key={`${place.kind} ${place.id ?? ""}`}
        place={place}
        heading={
          <div className="w-72">
            <PlaceSelect value={place} onChange={setPlace} />
          </div>
        }
      />
    </div>
  );
}
