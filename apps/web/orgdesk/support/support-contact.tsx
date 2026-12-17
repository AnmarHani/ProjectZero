// SPDX-License-Identifier: AGPL-3.0-only

import { useTranslation } from "@plane/i18n";
import { useBrand } from "@plane/utils";
import type { TBrand } from "@plane/utils";

/** Who to ask for help, as org admins set it under Branding. Nothing while they have not. */
export function OrgdeskSupportContact({ support }: { support?: TBrand["support"] }) {
  const { t } = useTranslation();
  const saved = useBrand().support;
  const { label, target } = support ?? saved;
  if (!target) return null;

  const isWeb = target.startsWith("https://");
  return (
    <p className="text-body-xs-regular">
      {t("od-common:support")}{" "}
      <a
        href={isWeb ? target : `mailto:${target}`}
        {...(isWeb && { target: "_blank", rel: "noreferrer" })}
        className="font-medium underline"
      >
        <bdi>{label || target}</bdi>
      </a>
    </p>
  );
}
