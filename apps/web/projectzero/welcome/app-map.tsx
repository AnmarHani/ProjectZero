// SPDX-License-Identifier: AGPL-3.0-only

import type { ReactNode } from "react";
import {
  AiStarFourOutline,
  DashboardsOutline,
  HelpOutline,
  InboxOutline,
  DocumentationOutline,
  SearchOutline,
  YourWorkOutline,
} from "@makeplane/propel/icons";
import { useTranslation } from "@plane/i18n";
import { cn, useBrand } from "@plane/utils";

export const PLACES = ["work", "requests", "inbox", "help"] as const;
export type TPlace = (typeof PLACES)[number];

type Props = {
  name: string;
  photo?: string;
  /** The place that is being explained. Without `onPlace` the picture is only looked at. */
  place?: TPlace;
  onPlace?: (place: TPlace) => void;
};

/** The app in small: real words, in the reader's language and theme, with the four places everybody needs. */
export function AppMap({ name, photo, place, onPlace }: Props) {
  const { t } = useTranslation();
  const { product_name } = useBrand();
  const spot = (key: TPlace, children: ReactNode, className?: string) => {
    const isShown = place === key;
    const look = cn("rounded-md transition-shadow", { "ring-3 ring-[#f0a92e]": isShown }, className);
    if (!onPlace) return <span className={look}>{children}</span>;
    return (
      <button
        type="button"
        aria-pressed={isShown}
        aria-label={t(`pz-welcome:places.${key}.title`)}
        onClick={() => onPlace(key)}
        className={cn(look, "hover:ring-3 hover:ring-[#f0a92e]/50")}
      >
        {children}
      </button>
    );
  };
  const line = "h-2 rounded-full bg-layer-3";

  return (
    <div
      {...(!onPlace && { role: "img", "aria-label": t("pz-welcome:map") })}
      className="flex flex-col overflow-hidden rounded-lg border border-subtle bg-layer-1 text-primary shadow-raised-300"
    >
      <div className="flex items-center gap-2 px-3 py-2">
        <span className="truncate text-body-xs-semibold">{product_name}</span>
        <span className="mx-auto flex h-6 w-1/3 items-center rounded-md bg-surface-1 px-2">
          <SearchOutline className="size-3 text-tertiary" aria-hidden="true" />
        </span>
        {spot("help", <HelpOutline className="m-1 size-4" aria-hidden="true" />)}
        {photo ? (
          <img src={photo} alt="" className="pz-arrive size-7 rounded-full object-cover" />
        ) : (
          <span
            key={name[0]}
            className="pz-arrive grid size-7 place-items-center rounded-full bg-accent-primary text-caption-md-medium text-on-color"
          >
            {name.trim()[0]?.toUpperCase()}
          </span>
        )}
      </div>
      <div className="mx-1.5 mb-1.5 flex h-72 overflow-hidden rounded-md bg-surface-1">
        <div className="flex w-[38%] flex-col gap-1 border-e border-subtle p-2 text-body-xs-medium">
          {spot(
            "work",
            <>
              <YourWorkOutline className="size-3.5 shrink-0" aria-hidden="true" />
              <span className="truncate">{t("sidebar.your_work")}</span>
            </>,
            "flex items-center gap-2 bg-layer-2 px-2 py-1.5"
          )}
          {spot(
            "inbox",
            <>
              <InboxOutline className="size-3.5 shrink-0" aria-hidden="true" />
              <span className="truncate">{t("sidebar.inbox")}</span>
              <span className="ms-auto rounded bg-accent-subtle px-1 text-caption-sm-medium text-accent-primary">
                2
              </span>
            </>,
            "flex items-center gap-2 px-2 py-1.5"
          )}
          <span className="flex items-center gap-2 px-2 py-1.5 text-tertiary">
            <DashboardsOutline className="size-3.5" aria-hidden="true" />
            <span className={cn(line, "w-1/2")} />
          </span>
          <span className="flex items-center gap-2 px-2 py-1.5 text-tertiary">
            <DocumentationOutline className="size-3.5" aria-hidden="true" />
            <span className={cn(line, "w-1/3")} />
          </span>
          <span className={cn(line, "mx-2 mt-4 w-2/3")} />
          <span className={cn(line, "mx-2 mt-3 w-1/2")} />
          <span className={cn(line, "mx-2 mt-3 w-3/5")} />
        </div>
        <div className="relative flex min-w-0 flex-1 flex-col gap-3 p-3">
          {spot(
            "requests",
            <>
              <span className="truncate text-start text-body-xs-semibold">
                {t("pz-your-work:need.title", { name: name.trim() })}
              </span>
              <span className="h-6 w-full rounded border border-subtle bg-surface-1" />
              <span className="flex gap-1.5">
                <span className="h-5 w-12 rounded border border-subtle" />
                <span className="h-5 w-16 rounded border border-subtle" />
              </span>
            </>,
            "flex flex-col gap-2 border border-subtle bg-layer-2 p-2.5"
          )}
          {["w-5/6", "w-2/3", "w-3/4"].map((width) => (
            <span key={width} className="flex items-center gap-2 border-b border-subtle pb-3">
              <span className="size-3 rounded-full border-2 border-accent-strong" />
              <span className={cn(line, width)} />
            </span>
          ))}
          <span className="absolute end-2 bottom-2 grid size-8 place-items-center rounded-full border border-subtle bg-surface-1 text-accent-primary shadow-raised-200">
            <AiStarFourOutline className="size-4" aria-hidden="true" />
          </span>
        </div>
      </div>
    </div>
  );
}
