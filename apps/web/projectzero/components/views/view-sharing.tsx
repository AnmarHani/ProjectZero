/**
 * Copyright (c) 2023-present Plane Software, Inc. and contributors
 * SPDX-License-Identifier: AGPL-3.0-only
 * See the LICENSE file for details.
 */

import { RadioGroupField, RadioGroupFieldOption } from "@makeplane/propel/components/radio-group-field";
import { useTranslation } from "@plane/i18n";
import { ProjectZeroAudiencePicker } from "../audience-picker";
import type { TSharingValue } from "./sharing";

type Props = {
  value: TSharingValue;
  onChange: (value: TSharingValue) => void;
  place: "project" | "list" | "workspace";
  readOnly?: boolean;
  error?: string;
};

export function ProjectZeroViewSharing({ value, onChange, place, readOnly, error }: Props) {
  const { t } = useTranslation();
  const everyone = t(place === "workspace" ? "pz-views:everyone" : `pz-views:${place}`);
  return (
    <div className="space-y-2">
      {readOnly ? (
        <p className="text-body-sm-medium">
          {value.sharing === "everyone"
            ? everyone
            : value.sharing === "private"
              ? t("common.access.private")
              : t("pz-views:shared")}
        </p>
      ) : (
        <>
          <RadioGroupField<TSharingValue["sharing"]>
            name="view-sharing"
            size="lg"
            density="comfortable"
            orientation="vertical"
            label={t("pz-views:who")}
            value={value.sharing}
            onValueChange={(sharing) => onChange({ ...value, sharing })}
          >
            <RadioGroupFieldOption value="private" label={t("pz-views:private")} />
            <RadioGroupFieldOption value="everyone" label={everyone} />
            <RadioGroupFieldOption value="audience" label={t("pz-views:audience")} />
          </RadioGroupField>
          {value.sharing === "audience" && (
            <ProjectZeroAudiencePicker
              kinds={["person", "team", "department"]}
              label={t("pz-views:choose")}
              value={value.audience}
              onChange={(audience) => onChange({ ...value, audience })}
              error={error}
            />
          )}
        </>
      )}
      <p className="text-body-xs-regular text-secondary">{t("pz-views:hint")}</p>
    </div>
  );
}
