// Copyright (c) 2023-present Plane Software, Inc. and contributors
// SPDX-License-Identifier: AGPL-3.0-only
// See the LICENSE file for details.

import { useRef, useState } from "react";
import type { KeyboardEvent, ReactNode } from "react";
import { observer } from "mobx-react";
import { Icon } from "@makeplane/propel/components/icon";
import { IconButton } from "@makeplane/propel/components/icon-button";
import { InputField } from "@makeplane/propel/components/input-field";
import { Popover, PopoverContent, PopoverTrigger } from "@makeplane/propel/components/popover";
import {
  BracesOutline,
  ChevronDownOutline,
  ChevronRightOutline,
  CodeOutline,
  SearchOutline,
} from "@makeplane/propel/icons";
import { useTranslation } from "@plane/i18n";
import { StepIcon } from "../../look";
import type { Step } from "../../model";
import { stepOf } from "../graph";
import { useSpeaker } from "../say";
import { partName, titleOf, type Speaker } from "../sentence";
import { useFlowStore } from "../store";
import { entriesOf, expression, insideOf, pathText, shortly, sourcesFor, type Entry, type Path } from "../values";

/** What a field can work with, so that it is offered first. */
export type Suits = (value: unknown, path: Path) => boolean;
type Anchor = { getBoundingClientRect: () => DOMRect };

type Props = {
  step: Step;
  open: boolean;
  onOpenChange: (open: boolean) => void;
  /** Gives the whole `{{ … }}`. */
  choose: (expression: string) => void;
  /** Opens a new value for typing by hand. */
  write: () => void;
  suits?: Suits;
  /** For a text a person or a project stands for its name. */
  asText?: boolean;
  /** Where the window stands when it was not opened with the button. */
  anchor?: Anchor;
  children?: ReactNode;
};

const isRecord = (value: unknown): value is Record<string, unknown> =>
  !!value && typeof value === "object" && !Array.isArray(value);
const first = (value: unknown) => (Array.isArray(value) ? value[0] : value);

/** The path that a text takes: a person stands there with their name. Nothing for what would come out as data. */
function textPath({ path, value }: Entry): Path | null {
  const one = first(value);
  if (!isRecord(one)) return path;
  return "name" in one ? [...path, "name"] : null;
}

/** Everything within that suits, but not the insides of what suits already. */
function suited(entries: Entry[], suits: Suits, found: Entry[] = []): Entry[] {
  for (const entry of entries) {
    if (suits(entry.value, entry.path)) found.push(entry);
    else if (entry.isOpenable && entry.depth < 2) suited(insideOf(entry), suits, found);
  }
  return found;
}

/** The steps before this one with what they give, as a window to choose from. */
export const ValuePicker = observer(function ValuePicker(props: Props) {
  const { step, open, onOpenChange, choose, write, anchor, children } = props;
  const { t } = useTranslation();
  return (
    <Popover open={open} onOpenChange={onOpenChange}>
      {children ?? <PopoverTrigger render={<span className="sr-only" />} nativeButton={false} tabIndex={-1} />}
      <PopoverContent side="bottom" align="end" sideOffset={4} anchor={anchor} aria-label={t("pz-flow:values.title")}>
        <div className="-m-1 flex max-h-96 w-80 max-w-[calc(100vw-2rem)] flex-col">
          <Values
            {...props}
            step={step}
            choose={(made) => {
              choose(made);
              onOpenChange(false);
            }}
            write={() => {
              onOpenChange(false);
              write();
            }}
          />
        </div>
      </PopoverContent>
    </Popover>
  );
});

const Values = observer(function Values({ step, choose, write, suits, asText = false }: Props) {
  const { t } = useTranslation();
  const store = useFlowStore();
  const speaker = useSpeaker();
  const list = useRef<HTMLDivElement>(null);
  const [search, setSearch] = useState("");
  const wanted = search.trim().toLocaleLowerCase();
  const sources = sourcesFor(store.graph, store.kinds, step.id, store.outputs);
  const { inputs } = (sources.find(({ path }) => path[0] === "trigger")?.step?.params ?? {}) as {
    inputs?: { key: string; label: string }[];
  };
  const nameOf = (entry: Entry) =>
    (entry.path[1] === "inputs" && inputs?.find(({ key }) => key === entry.path.at(-1))?.label) ||
    partName(String(entry.path.at(-1)), speaker);
  const pick = (entry: Entry) => {
    const path = asText ? textPath(entry) : entry.path;
    if (path) choose(expression(path));
  };
  const general: Entry[] = (["today", "now"] as const).map((key) => ({
    path: [key],
    value: key === "today" ? new Date().toISOString().slice(0, 10) : "",
    depth: 0,
    isOpenable: false,
  }));

  const move = (event: KeyboardEvent) => {
    const isFirst = event.key === "Enter" && !!wanted && event.target instanceof HTMLInputElement;
    if (event.key !== "ArrowDown" && event.key !== "ArrowUp" && !isFirst) return;
    event.preventDefault();
    const rows = [...(list.current?.querySelectorAll<HTMLElement>("[data-value]") ?? [])];
    if (isFirst) return rows[0]?.click();
    const at = rows.indexOf(document.activeElement as HTMLElement) + (event.key === "ArrowDown" ? 1 : -1);
    if (at < 0) list.current?.parentElement?.querySelector("input")?.focus();
    else rows[Math.min(at, rows.length - 1)]?.focus();
  };

  const rowProps = { pick, nameOf, wanted, asText, speaker };
  return (
    // oxlint-disable-next-line jsx-a11y/no-static-element-interactions -- the arrow keys go from the search to its results
    <div className="flex min-h-0 flex-1 flex-col" onKeyDown={move}>
      <div className="p-2">
        <InputField
          type="search"
          dir="auto"
          size="md"
          orientation="vertical"
          value={search}
          placeholder={t("pz-flow:values.search")}
          aria-label={t("pz-flow:values.search")}
          startIcon={<Icon icon={SearchOutline} tint="tertiary" />}
          onChange={(event) => setSearch(event.target.value)}
        />
      </div>
      <div
        ref={list}
        className="group vertical-scrollbar relative scrollbar-sm min-h-0 flex-1 overflow-y-auto px-2 pb-2"
      >
        {!sources.length && !wanted && (
          <p className="px-2 py-2 text-body-xs-regular text-secondary">{t("pz-flow:values.none")}</p>
        )}
        <p className="hidden px-2 py-2 text-body-xs-regular text-secondary group-not-has-[[data-value]]:block">
          {t("pz-flow:values.nothing")}
        </p>
        {sources.map(({ key, step: source, path, data, isSample }) => {
          const entries = entriesOf(data, path);
          const best = suits && !wanted ? suited(entries, suits).slice(0, 5) : [];
          const name = key === "loop" ? t("pz-flow:values.entry") : source ? titleOf(source, speaker) : "";
          return (
            <section key={key} aria-label={name} className="pb-2 not-has-[[data-value]]:hidden">
              <h4 className="flex items-center gap-2 px-2 py-1.5">
                <StepIcon kind={source ? store.kinds.get(source.kind) : undefined} size="xs" />
                <bdi className="min-w-0 flex-1 truncate text-caption-md-medium text-secondary">{name}</bdi>
                <span className="shrink-0 text-caption-sm-regular text-tertiary">
                  {t(isSample ? "pz-flow:values.sample" : "pz-flow:values.from_run")}
                </span>
              </h4>
              {best.map((entry) => (
                <Row
                  key={`best.${pathText(entry.path)}`}
                  entry={{ ...entry, depth: 0, isOpenable: false }}
                  isBest
                  {...rowProps}
                />
              ))}
              {best.length > 0 && best.length < entries.length ? (
                <Rest>
                  {entries.map((entry) => (
                    <Row key={pathText(entry.path)} entry={entry} {...rowProps} />
                  ))}
                </Rest>
              ) : (
                !best.length && entries.map((entry) => <Row key={pathText(entry.path)} entry={entry} {...rowProps} />)
              )}
            </section>
          );
        })}
        <section aria-label={t("pz-flow:values.general")} className="not-has-[[data-value]]:hidden">
          <h4 className="px-2 py-1.5 text-caption-md-medium text-secondary">{t("pz-flow:values.general")}</h4>
          {general.map((entry) => (
            <Row key={pathText(entry.path)} entry={entry} {...rowProps} />
          ))}
        </section>
      </div>
      <button
        type="button"
        onClick={write}
        className="flex items-center gap-2 border-t border-subtle px-4 py-2.5 text-start text-body-xs-medium text-secondary hover:bg-layer-transparent-hover hover:text-primary focus-visible:outline-2 focus-visible:outline-accent-strong"
      >
        <CodeOutline aria-hidden="true" className="size-4" />
        {t("pz-flow:values.write")}
      </button>
    </div>
  );
});

/** What suits less, folded away. */
function Rest({ children }: { children: ReactNode }) {
  const { t } = useTranslation();
  const [isOpen, setIsOpen] = useState(false);
  if (isOpen) return children;
  return (
    <button
      type="button"
      data-value
      className="rounded-md px-2 py-1.5 text-caption-md-medium text-accent-primary hover:underline focus-visible:outline-2 focus-visible:outline-accent-strong"
      onClick={() => setIsOpen(true)}
    >
      {t("pz-flow:values.all")}
    </button>
  );
}

type RowProps = {
  entry: Entry;
  isBest?: boolean;
  pick: (entry: Entry) => void;
  nameOf: (entry: Entry) => string;
  wanted: string;
  asText: boolean;
  speaker: Speaker;
};

function Row({ entry, isBest = false, ...rest }: RowProps) {
  const { pick, nameOf, wanted, asText, speaker } = rest;
  const { t } = speaker;
  const [isUnfolded, setIsUnfolded] = useState(false);
  const inside = entry.isOpenable ? insideOf(entry) : [];
  const isHit = (one: Entry): boolean =>
    [nameOf(one), String(one.path.at(-1)), shortly(one.value)].some((text) =>
      text.toLocaleLowerCase().includes(wanted)
    );
  const hitsInside = wanted ? inside.some((one) => isHit(one) || insideOf(one).some(isHit)) : false;
  if (wanted && !isHit(entry) && !hitsInside) return null;
  const isOpen = isUnfolded || hitsInside;
  const isFound = !wanted || isHit(entry);
  const canPick = !asText || !!textPath(entry);
  const name = isBest ? entry.path.slice(-2).map((part) => partName(String(part), speaker)) : [nameOf(entry)];
  const label = isBest && entry.path.length > 2 ? name.join(" › ") : nameOf(entry);
  const shown = shortly(entry.value);
  return (
    <>
      <div className="flex items-center" style={{ paddingInlineStart: entry.depth * 16 }}>
        <button
          type="button"
          // What is only there for something within is passed over by the arrow keys.
          data-value={isFound ? pathText(entry.path) : undefined}
          aria-expanded={canPick ? undefined : isOpen}
          onClick={() => (canPick ? pick(entry) : setIsUnfolded(!isOpen))}
          className="flex min-h-8 min-w-0 flex-1 items-center gap-2 rounded-md px-2 py-1 text-start hover:bg-layer-transparent-hover focus-visible:outline-2 focus-visible:outline-accent-strong"
        >
          <bdi className="max-w-[60%] shrink-0 truncate text-body-xs-medium text-primary">{label}</bdi>
          <bdi className="min-w-0 flex-1 truncate text-end text-caption-md-regular text-tertiary">
            {shown || (Array.isArray(entry.value) ? t("pz-flow:values.empty_list") : "")}
          </bdi>
        </button>
        {entry.isOpenable && (
          <IconButton
            variant="ghost"
            size="sm"
            aria-expanded={isOpen}
            aria-label={t("pz-flow:values.inside", { name: nameOf(entry) })}
            icon={
              isOpen ? (
                <ChevronDownOutline className="size-4" />
              ) : (
                <ChevronRightOutline className="size-4 rtl:-scale-x-100" />
              )
            }
            onClick={() => setIsUnfolded(!isOpen)}
          />
        )}
      </div>
      {isOpen && inside.map((one) => <Row key={pathText(one.path)} entry={one} {...rest} />)}
    </>
  );
}

/** Beside the name of a setting: opens the window, and types by hand where nothing fits. */
export function InsertButton({ isOpen }: { isOpen: boolean }) {
  const { t } = useTranslation();
  return (
    <PopoverTrigger
      render={
        <IconButton
          variant="ghost"
          size="sm"
          aria-label={t("pz-flow:values.insert")}
          title={t("pz-flow:values.insert")}
          aria-expanded={isOpen}
          icon={<Icon icon={BracesOutline} />}
        />
      }
    />
  );
}

export const useStep = (id: string) => stepOf(useFlowStore().graph, id);
