// SPDX-License-Identifier: AGPL-3.0-only

import type { ReactNode } from "react";
import Link from "next/link";
import { useSearchParams } from "next/navigation";
import { useTranslation } from "@plane/i18n";
import { useBrand } from "@plane/utils";
import { Sentence } from "@/orgdesk/i18n/sentence";

/** The numbers in `apps/api/orgdesk/org/identity.py`. */
const REFUSALS: Record<string, string> = {
  "5801": "identity_reused",
  "5802": "domain_not_allowed",
  // A team's link without an account: the request waits, and the page never names the team (FR-03.15).
  "5803": "join_waiting",
};
const DOMAINS = /^[\w.-]+(,[\w.-]+)*$/;

/** What to do now, for the refusals that Plane does not know. */
export function signInRefusal(code: string): ReactNode {
  return REFUSALS[code] ? <Refusal name={REFUSALS[code]} /> : undefined;
}

function Refusal({ name }: { name: string }) {
  const { t, currentLocale } = useTranslation();
  const { label, target } = useBrand().support;
  // Whoever made the link may have written anything here.
  const domains = useSearchParams().get("domain") ?? "";

  if (name === "domain_not_allowed") {
    if (!DOMAINS.test(domains)) return t("od-signin-errors:account_not_allowed");
    const domain = new Intl.ListFormat(currentLocale, { type: "disjunction" }).format(domains.split(","));
    return t("od-signin-errors:domain_not_allowed", { domain });
  }
  return t(`od-signin-errors:${name}`, { contact: label || target || t("od-signin-errors:org_admin") });
}

/** Plane's messages that end in a link. */
export function SentenceWithLink({ name, href }: { name: "registered" | "no_account"; href: string }) {
  const { t } = useTranslation();
  const link = (
    <Link className="font-medium underline underline-offset-4 transition-all hover:font-bold" href={href}>
      {t(`od-signin-errors:${name}.link`)}
    </Link>
  );
  return <Sentence id={`od-signin-errors:${name}.text`} parts={{ link }} />;
}
