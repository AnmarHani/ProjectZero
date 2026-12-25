// SPDX-License-Identifier: AGPL-3.0-only

import { useDeferredValue, useEffect, useMemo, useRef, useState } from "react";
import type { KeyboardEvent } from "react";
import Link from "next/link";
import { Button } from "@makeplane/propel/components/button";
import { Icon } from "@makeplane/propel/components/icon";
import { InputField } from "@makeplane/propel/components/input-field";
import { ChevronRightOutline, SearchOutline } from "@makeplane/propel/icons";
import { useTranslation } from "@plane/i18n";
import { cn } from "@plane/utils";
import type { TPart } from "./guide";
import { Method, Path } from "./method";
import { summaryOf } from "./model";
import { useReference } from "./reference";
import { search } from "./search";
import type { TOperation } from "./types";

/** Enough to choose from. Whoever wants more can have all of them. */
const FIRST = 50;
const ROW =
  "rounded-md text-start outline-none hover:bg-layer-transparent-hover focus-visible:ring-2 focus-visible:ring-accent-strong focus-visible:ring-inset aria-[current=page]:bg-layer-transparent-selected";

/** A sentence as the name of a row: without the marks around code and without its full stop. */
export const plainName = (summary: string) => summary.replaceAll("`", "").replace(/\.$/, "");

type RowProps = { operation: TOperation; isCurrent: boolean; hasPath?: boolean; onOpen: () => void };

function Row({ operation, isCurrent, hasPath, onOpen }: RowProps) {
  const { language, hrefOf } = useReference();
  const { id, method, path } = operation;
  return (
    <li>
      <Link
        href={hrefOf(id)}
        aria-current={isCurrent ? "page" : undefined}
        data-row
        onClick={onOpen}
        className={cn(
          ROW,
          "flex gap-2 px-2 py-1.5 text-body-xs-regular text-secondary aria-[current=page]:text-primary"
        )}
      >
        <Method method={method} className="w-12 pt-px text-caption-sm-semibold" />
        <span className="flex min-w-0 flex-1 flex-col gap-0.5">
          <span className="line-clamp-2">{plainName(summaryOf(operation, language))}</span>
          {hasPath && <Path path={path} className="font-code text-caption-sm-regular text-tertiary rtl:text-end" />}
        </span>
      </Link>
    </li>
  );
}

type Props = {
  currentId?: string;
  guide: TPart[];
  /** Something was chosen, so on a phone the list gives way to it. */
  onOpen: () => void;
};

/** The guide and every operation by its area, with a search over all of them. The arrows move from row to row. */
export function OperationList({ currentId, guide, onOpen }: Props) {
  const { t } = useTranslation();
  const { reference, language, hrefOf } = useReference();
  const { entries, groups, names, operations } = reference;
  const list = useRef<HTMLElement>(null);
  const [typed, setTyped] = useState("");
  const [isWhole, setIsWhole] = useState(false);
  const [toggled, setToggled] = useState<Record<string, boolean>>({});
  const asked = useDeferredValue(typed);
  const found = useMemo(() => search(entries, asked), [entries, asked]);
  const current = operations.find(({ id }) => id === currentId);
  const currentArea = current && (current.tags[0] ?? "");
  const isSearching = !!asked.trim();

  // Who comes by a link sees where in the list they are.
  useEffect(() => {
    list.current?.querySelector('[aria-current="page"]')?.scrollIntoView({ block: "nearest" });
  }, [currentId, isSearching]);

  const move = (event: KeyboardEvent) => {
    const step = { ArrowDown: 1, ArrowUp: -1 }[event.key];
    const isTyping = event.target instanceof HTMLInputElement;
    if (!step && !(event.key === "Enter" && isTyping)) return;
    const rows = [...(list.current?.querySelectorAll<HTMLElement>("[data-row]") ?? [])];
    const at = rows.indexOf(document.activeElement as HTMLElement);
    const next = at < 0 ? rows[0] : rows[at + (step ?? 0)];
    event.preventDefault();
    if (event.key === "Enter") return found.length ? rows[0]?.click() : undefined;
    (next ?? (step === -1 ? list.current?.querySelector("input") : undefined))?.focus();
  };

  const row = (operation: TOperation, hasPath?: boolean) => (
    <Row
      key={operation.id}
      operation={operation}
      isCurrent={operation.id === currentId}
      hasPath={hasPath}
      onOpen={onOpen}
    />
  );

  return (
    // The keys are an addition: every row is a link that Tab reaches too.
    // oxlint-disable-next-line jsx-a11y/no-noninteractive-element-interactions
    <nav
      ref={list}
      aria-label={t("pz-api-reference:list.label")}
      onKeyDown={move}
      className="flex min-h-0 flex-1 flex-col"
    >
      <div className="px-4 pb-3">
        <InputField
          size="lg"
          type="search"
          orientation="vertical"
          dir="auto"
          aria-label={t("pz-api-reference:list.search")}
          placeholder={t("pz-api-reference:list.search")}
          startIcon={<Icon icon={SearchOutline} />}
          value={typed}
          onChange={(event) => {
            setTyped(event.target.value);
            setIsWhole(false);
          }}
        />
      </div>
      <p role="status" className="sr-only">
        {isSearching && t("pz-api-reference:list.found", { count: found.length })}
      </p>
      <div className="vertical-scrollbar scrollbar-sm min-h-0 flex-1 overflow-y-auto px-2 pb-6">
        {isSearching ? (
          <>
            {found.length === 0 && (
              <div className="flex flex-col gap-1 px-2 py-4">
                <p className="text-body-xs-medium text-primary">{t("pz-api-reference:list.nothing")}</p>
                <p className="text-body-xs-regular text-secondary">{t("pz-api-reference:list.nothing_about")}</p>
              </div>
            )}
            <ul className="flex flex-col gap-px">
              {(isWhole ? found : found.slice(0, FIRST)).map((each) => row(each, true))}
            </ul>
            {!isWhole && found.length > FIRST && (
              <div className="p-2">
                <Button
                  variant="secondary"
                  size="sm"
                  stretch="auto"
                  label={t("pz-api-reference:list.all", { count: found.length })}
                  onClick={() => setIsWhole(true)}
                />
              </div>
            )}
          </>
        ) : (
          <>
            <Link
              href={hrefOf()}
              data-row
              aria-current={currentId ? undefined : "page"}
              onClick={onOpen}
              className={cn(ROW, "block px-2 py-1.5 text-body-xs-medium text-primary")}
            >
              {t("pz-api-reference:guide")}
            </Link>
            {!currentId && (
              <ul className="mb-2 flex flex-col">
                {guide.map(({ id, level, title }) => (
                  <li key={id}>
                    <Link
                      href={`${hrefOf()}#${id}`}
                      data-row
                      onClick={onOpen}
                      className={cn(
                        ROW,
                        "block py-1 pe-2 text-body-xs-regular text-secondary",
                        level > 1 ? "ps-9" : "ps-5"
                      )}
                    >
                      {title}
                    </Link>
                  </li>
                ))}
              </ul>
            )}
            {groups.map(({ area, count, sections }) => {
              const isOpen = toggled[area] ?? area === currentArea;
              return (
                <section key={area} className="mt-px">
                  <button
                    type="button"
                    data-row
                    aria-expanded={isOpen}
                    className={cn(
                      ROW,
                      "flex w-full cursor-pointer items-center gap-1.5 px-2 py-1.5 text-body-xs-medium text-primary"
                    )}
                    onClick={() => setToggled({ ...toggled, [area]: !isOpen })}
                  >
                    <span className="min-w-0 flex-1">
                      {names[language][area] ?? t("pz-api-reference:list.every_token")}
                    </span>
                    <span className="text-caption-md-regular text-tertiary tabular-nums">{count}</span>
                    <span
                      className={cn(
                        "shrink-0 transition-transform motion-reduce:transition-none",
                        isOpen && "rotate-90 rtl:-rotate-90"
                      )}
                    >
                      <ChevronRightOutline
                        className="pz-mirror-inline size-3.5 text-tertiary"
                        aria-hidden
                        focusable={false}
                      />
                    </span>
                  </button>
                  {isOpen &&
                    sections.map(({ subject, operations: inside }) => (
                      <div key={subject} className="pb-2">
                        {sections.length > 1 && (
                          <p
                            dir={subject ? "ltr" : undefined}
                            className={cn(
                              "px-2 pt-2 pb-1 text-caption-sm-regular text-tertiary",
                              subject && "font-code rtl:text-end"
                            )}
                          >
                            {subject ? subject.replace(/\{[^}]+\}/g, "…") : t("pz-api-reference:list.others")}
                          </p>
                        )}
                        <ul className="flex flex-col gap-px">{inside.map((each) => row(each))}</ul>
                      </div>
                    ))}
                </section>
              );
            })}
          </>
        )}
      </div>
    </nav>
  );
}
