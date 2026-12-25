// SPDX-License-Identifier: AGPL-3.0-only

import { useEffect, useRef } from "react";
import { useTranslation } from "@plane/i18n";
import { calculateTimeAgo } from "@plane/utils";
import { isolated } from "@/projectzero/i18n/label";
import type { TDecision } from "../types";

/** In the place of the buttons when somebody else has decided the step. */
export function DecidedNotice({ decision: { decision, by, at } }: { decision: TDecision }) {
  const { t } = useTranslation();
  const name = by ? isolated(by.display_name) : t("pz-approvals:by_other.somebody");
  const text = useRef<HTMLParagraphElement>(null);
  useEffect(() => {
    // The pressed button is gone, and the keyboard must not start again at the top of the page.
    if (document.activeElement === document.body) text.current?.focus();
  }, []);
  return (
    <p ref={text} role="alert" tabIndex={-1} className="outline-none">
      <span className="text-body-xs-medium text-primary">
        {t(`pz-approvals:by_other.${decision}`, { name, ago: calculateTimeAgo(at) })}
      </span>{" "}
      {t("pz-approvals:by_other.nothing_more")}
    </p>
  );
}
