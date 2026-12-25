// SPDX-License-Identifier: AGPL-3.0-only

import { useEffect } from "react";
import { useLocation } from "react-router";
import { useTranslation } from "@plane/i18n";
import { cn } from "@plane/utils";
import { Downloads } from "./downloads";
import type { TPart } from "./guide";
import { Blocks } from "./markdown";
import { useReference } from "./reference";

const HEADINGS: Record<number, string> = {
  1: "mt-12 mb-3 text-h5-semibold",
  2: "mt-9 mb-2 text-h6-semibold",
};

/** What holds for every address: signing in, lists, refusals and how the usual things are done. */
export function GuidePage({ parts }: { parts: TPart[] }) {
  const { t } = useTranslation();
  const { reference } = useReference();
  const { hash, key } = useLocation();

  useEffect(() => {
    if (hash) document.getElementById(hash.slice(1))?.scrollIntoView();
    // Also when the same heading is chosen again.
  }, [hash, key]);

  return (
    <article className="mx-auto w-full max-w-190 px-page-x py-9 lg:px-12">
      <header className="mb-6 flex flex-col gap-2">
        <h1 className="text-h4-semibold text-primary">{t("pz-api-reference:title")}</h1>
        <p className="text-body-sm-regular text-secondary">
          {t("pz-api-reference:about", { count: reference.operations.length })}
        </p>
      </header>
      <Downloads />
      <div className="text-body-sm-regular leading-relaxed text-secondary">
        {parts.map(({ id, level, title, blocks }) => {
          const Heading = level === 1 ? "h2" : "h3";
          return (
            <section key={id} aria-labelledby={id}>
              <Heading id={id} className={cn("scroll-mt-6 text-primary", HEADINGS[level] ?? HEADINGS[2])}>
                {title}
              </Heading>
              <Blocks blocks={blocks} />
            </section>
          );
        })}
      </div>
    </article>
  );
}
