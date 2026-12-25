// SPDX-License-Identifier: AGPL-3.0-only

import { NewTabOutline } from "@makeplane/propel/icons";
import { useTranslation } from "@plane/i18n";
import { label } from "@/projectzero/i18n/label";
import type { THelpLink } from "@/projectzero/services/portal.service";

/** Articles of the request type that may answer the question before it is asked. Nothing without any. */
export function ProjectZeroHelpLinks({ links }: { links: THelpLink[] }) {
  const { t, currentLocale } = useTranslation();
  if (links.length === 0) return null;
  return (
    <section
      aria-label={t("pz-new-request:help.title")}
      className="mb-5 flex flex-col gap-1.5 rounded-md border border-subtle bg-layer-1 px-3 py-2.5"
    >
      <h3 className="text-body-xs-medium text-primary">{t("pz-new-request:help.title")}</h3>
      <ul className="flex flex-col gap-1">
        {links.map(({ title, url }) => {
          const name = label(title, currentLocale);
          return (
            <li key={url} className="min-w-0">
              <a
                href={url}
                target="_blank"
                rel="noopener noreferrer"
                aria-label={t("pz-new-request:help.open", { page: name })}
                className="inline-flex max-w-full items-center gap-1.5 rounded-sm text-body-xs-regular text-accent-primary outline-none hover:underline focus-visible:ring-2 focus-visible:ring-accent-strong"
              >
                <span dir="auto" className="truncate">
                  {name}
                </span>
                <NewTabOutline className="size-3 shrink-0 rtl:-scale-x-100" aria-hidden="true" />
              </a>
            </li>
          );
        })}
      </ul>
    </section>
  );
}
