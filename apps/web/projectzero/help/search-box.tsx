// SPDX-License-Identifier: AGPL-3.0-only

import { InputField } from "@makeplane/propel/components/input-field";
import { SearchOutline } from "@makeplane/propel/icons";
import { Icon } from "@makeplane/propel/components/icon";
import { useTranslation } from "@plane/i18n";
import type { ReactNode } from "react";
import type { THelpLink } from "@/projectzero/services/help.service";
import { useHelpSearch } from "./use-help";

type Props = {
  typed: string;
  onType: (text: string) => void;
  renderLink: (link: THelpLink, className: string) => ReactNode;
  /** What stands there while nothing is searched. */
  children: ReactNode;
};

/** Searches the help while one types. */
export function HelpSearch({ typed, onType, renderLink, children }: Props) {
  const { t } = useTranslation();
  const { found, isSearching, error, retry } = useHelpSearch(typed);
  return (
    <>
      <InputField
        size="lg"
        type="search"
        orientation="vertical"
        aria-label={t("pz-help:search")}
        placeholder={t("pz-help:search")}
        startIcon={<Icon icon={SearchOutline} />}
        value={typed}
        onChange={(event) => onType(event.target.value)}
      />
      <p role="status" className="sr-only">
        {isSearching && found ? t("pz-help:found", { count: found.length }) : ""}
      </p>
      {!isSearching ? (
        children
      ) : error ? (
        <button type="button" onClick={() => void retry()} className="text-start text-body-sm-regular text-secondary">
          {t("pz-help:could_not_load")}. <span className="text-accent-primary underline">{t("common.retry")}</span>
        </button>
      ) : found?.length === 0 ? (
        <p className="text-body-sm-regular text-secondary">{t("pz-help:nothing_found")}</p>
      ) : (
        <ul className="-mx-2 flex flex-col">
          {found?.map((link) => (
            <li key={link.key}>
              {renderLink(
                link,
                "block w-full rounded-md px-2 py-2 text-start text-body-sm-medium text-primary hover:bg-layer-1"
              )}
            </li>
          ))}
        </ul>
      )}
    </>
  );
}
