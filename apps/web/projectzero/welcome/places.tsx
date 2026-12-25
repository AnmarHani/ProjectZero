// SPDX-License-Identifier: AGPL-3.0-only

import { useState } from "react";
import { observer } from "mobx-react";
import { useTranslation } from "@plane/i18n";
import { cn, getFileURL } from "@plane/utils";
import { useUser } from "@/hooks/store/user";
import { StepFrame } from "@/projectzero/setup/guide/step-frame";
import { AppMap, PLACES } from "./app-map";
import type { TPlace } from "./app-map";
import type { TWelcomeProps } from "./welcome";

/** The four places everybody needs. The list and the picture show the same one. */
export const PlacesScreen = observer(function PlacesScreen({ nav }: TWelcomeProps) {
  const { t } = useTranslation();
  const { data: user } = useUser();
  const [place, setPlace] = useState<TPlace>("work");
  return (
    <StepFrame
      nav={nav}
      title={t("pz-welcome:places.title")}
      about={t("pz-welcome:places.about")}
      stage={
        <AppMap
          name={user?.first_name || user?.display_name || ""}
          photo={getFileURL(user?.avatar_url ?? "")}
          place={place}
          onPlace={setPlace}
        />
      }
    >
      <ul className="flex flex-col gap-2">
        {PLACES.map((key) => {
          const isShown = key === place;
          return (
            <li key={key}>
              <button
                type="button"
                aria-expanded={isShown}
                onClick={() => setPlace(key)}
                className={cn(
                  "flex w-full flex-col gap-1 rounded-lg border-s-4 border-transparent px-4 py-3 text-start transition-colors hover:bg-layer-1",
                  { "border-[#f0a92e] bg-layer-1": isShown }
                )}
              >
                <span className="text-body-md-semibold text-primary">{t(`pz-welcome:places.${key}.title`)}</span>
                {isShown && (
                  <span className="text-body-sm-regular text-secondary">{t(`pz-welcome:places.${key}.about`)}</span>
                )}
              </button>
            </li>
          );
        })}
      </ul>
    </StepFrame>
  );
});
