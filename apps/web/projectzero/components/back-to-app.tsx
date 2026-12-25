// SPDX-License-Identifier: AGPL-3.0-only

import Link from "next/link";
import { Icon } from "@makeplane/propel/components/icon";
import { ArrowNarrowLeftOutline } from "@makeplane/propel/icons";
import { useTranslation } from "@plane/i18n";

/** Out of the personal settings when they are opened by their address, as from an email. */
export function BackToApp() {
  const { t } = useTranslation();
  return (
    <Link
      href="/"
      className="flex w-fit items-center gap-2 rounded-md px-2 py-1.5 text-body-xs-medium text-secondary outline-none hover:bg-layer-transparent-hover focus-visible:ring-2 focus-visible:ring-accent-strong"
    >
      <Icon icon={<ArrowNarrowLeftOutline className="pz-mirror-inline" aria-hidden focusable={false} />} size="sm" />
      {t("common.back")}
    </Link>
  );
}
