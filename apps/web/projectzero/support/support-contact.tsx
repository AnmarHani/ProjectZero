// SPDX-License-Identifier: AGPL-3.0-only

import { useTranslation } from "@plane/i18n";
import { useBrand } from "@plane/utils";
import type { TBrand } from "@plane/utils";

export function SupportLink({ label, target }: { label: string | null; target: string }) {
  const isWeb = target.startsWith("https://");
  return (
    <a
      href={isWeb ? target : `mailto:${target}`}
      {...(isWeb && { target: "_blank", rel: "noreferrer" })}
      className="font-medium underline"
    >
      <bdi>{label || target}</bdi>
    </a>
  );
}

/** Who to ask for help, as org admins set it under Branding. Nothing while they have not. */
export function ProjectZeroSupportContact({ support }: { support?: TBrand["support"] }) {
  const { t } = useTranslation();
  const saved = useBrand().support;
  const { label, target } = support ?? saved;
  if (!target) return null;
  return (
    <p className="text-body-xs-regular">
      {t("pz-common:support")} <SupportLink label={label} target={target} />
    </p>
  );
}
