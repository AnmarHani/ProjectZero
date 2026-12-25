// SPDX-License-Identifier: AGPL-3.0-only

import type { ReactNode } from "react";
import Link from "next/link";
import { useSearchParams } from "next/navigation";
import { useTranslation } from "@plane/i18n";
import { useBrand } from "@plane/utils";
import { Sentence } from "@/projectzero/i18n/sentence";

/** The numbers in `apps/api/projectzero/org/identity.py`, and two of Plane's. */
const REFUSALS: Record<string, string> = {
  "5065": "wrong_password",
  "5900": "too_many",
  "5801": "identity_reused",
  "5802": "domain_not_allowed",
  // A team's link without an account: the request waits, and the page never names the team.
  "5803": "join_waiting",
};
const DOMAINS = /^[\w.-]+(,[\w.-]+)*$/;

/** What to do now, for the refusals that Plane does not know or words worse. */
export function signInRefusal(code: string): ReactNode {
  return REFUSALS[code] ? <Refusal name={REFUSALS[code]} /> : undefined;
}

/** What to say when a form could not ask the server: too many from one network, or no answer at all. */
export function notAsked(busy: boolean): ReactNode {
  return <Refusal name={busy ? "busy_network" : "unreachable"} />;
}

function Refusal({ name }: { name: string }) {
  const { t, currentLocale } = useTranslation();
  const { label, target } = useBrand().support;
  // Whoever made the link may have written anything here.
  const domains = useSearchParams().get("domain") ?? "";

  if (name === "domain_not_allowed") {
    if (!DOMAINS.test(domains)) return t("pz-signin-errors:account_not_allowed");
    const domain = new Intl.ListFormat(currentLocale, { type: "disjunction" }).format(domains.split(","));
    return t("pz-signin-errors:domain_not_allowed", { domain });
  }
  return t(`pz-signin-errors:${name}`, { contact: label || target || t("pz-signin-errors:org_admin") });
}

/** Plane's messages that end in a link. */
export function SentenceWithLink({ name, href }: { name: "registered" | "no_account"; href: string }) {
  const { t } = useTranslation();
  const link = (
    <Link className="font-medium underline underline-offset-4 transition-all hover:font-bold" href={href}>
      {t(`pz-signin-errors:${name}.link`)}
    </Link>
  );
  return <Sentence id={`pz-signin-errors:${name}.text`} parts={{ link }} />;
}
