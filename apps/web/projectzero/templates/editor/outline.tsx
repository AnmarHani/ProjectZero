// SPDX-License-Identifier: AGPL-3.0-only

import { useEffect, useState } from "react";
import { Button } from "@makeplane/propel/components/button";
import { Icon } from "@makeplane/propel/components/icon";
import { IconButton } from "@makeplane/propel/components/icon-button";
import { Menu, MenuContent, MenuItem, MenuTrigger } from "@makeplane/propel/components/menu";
import { SelectField } from "@makeplane/propel/components/select-field";
import {
  AddOutline,
  ChevronDownOutline,
  ChevronRightOutline,
  DeleteOutline,
  MoreHorizontalOutline,
} from "@makeplane/propel/icons";
import { Membership } from "../project/membership";
import { TypeChip } from "../fields/type-chip";
import { useTranslation } from "@plane/i18n";
import type { TPayload, TRuleAsk } from "@/projectzero/services/template.service";
import {
  MAX_LEVELS,
  addItem,
  changeItem,
  indent,
  itemsOf,
  move,
  outdent,
  outline,
  PRIORITIES,
  removeItem,
} from "../draft";
import type { TItem } from "../draft";
import { DateChip } from "../dates/date-chip";
import type { RuleSentence } from "../dates/use-rule-check";
import { DateRuleControl } from "../dates/date-rule-control";
import { VariableText } from "./variable-text";
import { nameOf } from "./variable-menu";
import { ItemSchedule } from "./schedule";

type TChange = (edit: (now: TPayload) => TPayload) => void;

/** What a work item holds that this page does not change yet, so that nobody wonders where it went. */
const ALSO = ["cycle", "modules"];

type Controls = {
  sample?: TRuleAsk["sample"];
  select: (n: number) => void;
  onNew: () => void;
  selected: number | null;
};

type RowProps = Controls & {
  hasChildren: boolean;
  collapsed: boolean;
  toggle: (n: number) => void;
  item: TItem;
  depth: number;
  doc: TPayload;
  change: TChange;
  readOnly: boolean;
  problems?: string[];
  focus: boolean;
  onAdded: (n: number) => void;
};

function ItemRow({
  item,
  depth,
  doc,
  change,
  readOnly,
  problems,
  focus,
  onAdded,
  select,
  onNew,
  selected,
  hasChildren,
  collapsed,
  toggle,
  sample,
}: RowProps) {
  const { t, currentLocale } = useTranslation();
  const [dates, setDates] = useState(false);
  const [startWords, setStartWords] = useState<RuleSentence>();
  const [dueWords, setDueWords] = useState<RuleSentence>();
  const titleId = "pz-title-" + item.n;
  useEffect(() => {
    if (focus) document.getElementById(titleId)?.focus();
  }, [focus, titleId]);
  const set = (part: Partial<TItem>) => change((now) => changeItem(now, item.n, part));
  const variableLabel = (key: string) => {
    const v = doc.variables.find((row) => row.key === key);
    return v ? nameOf(v, currentLocale) : key;
  };
  const stateText = item.state?.name || (item.state?.group && t("pz-filters:state_group." + item.state.group));
  const chips = [
    stateText,
    item.team?.name,
    ...(item.assignees ?? []).map((row) =>
      "var" in row
        ? variableLabel(row.var)
        : "role" in row
          ? t("pz-templates:editor.properties.creator")
          : t("pz-templates:editor.properties.assignees")
    ),
    ...(item.labels ?? []).map((row) => row.name || (row.var && variableLabel(row.var))),
    item.estimate?.value,
    item.only_when && variableLabel(item.only_when.var),
  ].filter(Boolean);
  const priority = typeof item.priority === "string" ? item.priority : item.priority ? "var" : "none";
  const cycle = doc.kind === "cycle" ? doc.cycles?.[0] : undefined;
  const also = (doc.kind === "project" ? ["type", "fields"] : ALSO).filter((key) => {
    if (cycle && key === "cycle") return false;
    const value = item[key];
    return value !== undefined && value !== null && value !== "" && !(Array.isArray(value) && value.length === 0);
  });
  const errorId = `pz-template-item-${item.n}-problems`;

  return (
    <li
      id={"pz-item-" + item.n}
      role="treeitem"
      tabIndex={0}
      aria-level={depth + 1}
      aria-expanded={hasChildren ? !collapsed : undefined}
      aria-selected={selected === item.n}
      onKeyDown={(event) => {
        if (event.target !== event.currentTarget) return;
        const key = event.key;
        if (!["ArrowUp", "ArrowDown", "ArrowLeft", "ArrowRight", "Enter"].includes(key)) return;
        event.preventDefault();
        const down = key === "ArrowDown";
        const inward = currentLocale === "ar" ? key === "ArrowLeft" : key === "ArrowRight";
        const vertical = down || key === "ArrowUp";
        if (key === "Enter") select(item.n);
        else if (event.altKey) {
          if (!readOnly)
            change((now) =>
              vertical ? move(now, item.n, down ? 1 : -1) : inward ? indent(now, item.n) : outdent(now, item.n)
            );
        } else if (vertical) {
          const row = down ? event.currentTarget.nextElementSibling : event.currentTarget.previousElementSibling;
          if (row instanceof HTMLElement) row.focus();
        } else if (hasChildren && collapsed === inward) toggle(item.n);
        else if (!inward && item.parent) document.getElementById("pz-item-" + item.parent)?.focus();
        else if (inward && hasChildren) (event.currentTarget.nextElementSibling as HTMLElement | null)?.focus();
      }}
      className="flex flex-col gap-2 border-b border-subtle py-3 focus-visible:outline-accent-strong aria-selected:bg-layer-1"
      style={{ paddingInlineStart: depth * 16 }}
      aria-label={t("pz-templates:editor.item_number", { n: item.n })}
    >
      <div className="flex items-center gap-2">
        <div className="flex w-10 shrink-0 items-center justify-end">
          {hasChildren && (
            <IconButton
              size="sm"
              variant="ghost"
              aria-label={t(collapsed ? "pz-templates:editor.expand" : "pz-templates:editor.collapse")}
              icon={<Icon icon={collapsed ? ChevronRightOutline : ChevronDownOutline} />}
              onClick={() => toggle(item.n)}
            />
          )}
          <button
            type="button"
            aria-label={t("pz-templates:editor.show_properties", { n: item.n })}
            className="text-body-xs-medium text-accent-primary tabular-nums"
            onClick={() => select(item.n)}
          >
            {item.n}
          </button>
        </div>
        <VariableText
          id={titleId}
          label={t("pz-templates:editor.title_of", { n: item.n })}
          problemId={problems ? errorId : undefined}
          readOnly={readOnly}
          value={item.title ?? ""}
          variables={doc.variables}
          onChange={(title) => set({ title })}
          onNew={onNew}
        />
        <div className="shrink-0">
          <SelectField
            size="md"
            width="fit"
            aria-label={t("priority")}
            value={priority}
            disabled={readOnly || priority === "var"}
            onValueChange={(value) => set({ priority: value === "none" || !value ? undefined : value })}
            options={[
              ...PRIORITIES.map((key) => ({ value: key, label: t(key) })),
              ...(priority === "var" ? [{ value: "var", label: t("pz-templates:editor.priority_variable") }] : []),
            ]}
          />
        </div>
        {!readOnly && (
          <Menu>
            <MenuTrigger
              render={
                <IconButton
                  variant="ghost"
                  size="sm"
                  aria-label={t("pz-templates:editor.item_menu", { n: item.n })}
                  icon={<Icon icon={MoreHorizontalOutline} />}
                />
              }
            />
            <MenuContent side="bottom" align="end">
              <MenuItem
                icon={<Icon icon={AddOutline} />}
                disabled={depth + 1 >= MAX_LEVELS}
                label={t("pz-templates:editor.add_sub_item")}
                onClick={() => {
                  let added = 0;
                  change((now) => {
                    const { doc: next, n } = addItem(now, item.n);
                    added = n;
                    return next;
                  });
                  if (collapsed) toggle(item.n);
                  onAdded(added);
                }}
              />
              <MenuItem label={t("pz-templates:editor.indent")} onClick={() => change((now) => indent(now, item.n))} />
              <MenuItem
                label={t("pz-templates:editor.outdent")}
                onClick={() => change((now) => outdent(now, item.n))}
              />
              <MenuItem
                label={t("pz-templates:editor.move_up")}
                onClick={() => change((now) => move(now, item.n, -1))}
              />
              <MenuItem
                label={t("pz-templates:editor.move_down")}
                onClick={() => change((now) => move(now, item.n, 1))}
              />
              <MenuItem
                variant="danger"
                icon={<Icon icon={DeleteOutline} />}
                label={t("pz-templates:editor.delete_item")}
                onClick={() => change((now) => removeItem(now, item.n))}
              />
            </MenuContent>
          </Menu>
        )}
      </div>
      <div className="flex flex-wrap items-center gap-1 ps-10">
        <Button
          variant="ghost"
          size="sm"
          stretch="auto"
          label={t("pz-templates:editor.properties.action")}
          aria-label={t(readOnly ? "pz-templates:editor.show_properties" : "pz-templates:editor.open_properties", {
            n: item.n,
          })}
          onClick={() => select(item.n)}
        />
        {doc.kind !== "project" && (
          <TypeChip value={item.type} disabled={readOnly} onChange={(type) => set({ type })} />
        )}
        {doc.kind === "project" && <Membership doc={doc} item={item} set={set} readOnly={readOnly} />}
        {cycle && (
          <button
            type="button"
            className="min-h-7 rounded-full border border-subtle px-2 text-body-xs-medium text-secondary hover:bg-layer-2 aria-pressed:border-accent-strong aria-pressed:bg-accent-subtle aria-pressed:text-accent-primary"
            disabled={readOnly}
            aria-pressed={item.cycle === cycle.n}
            onClick={() => set({ cycle: item.cycle === cycle.n ? undefined : cycle.n })}
          >
            {t("pz-templates:editor.in_cycle")}
          </button>
        )}
        <DateChip
          expanded={dates}
          toggle={() => setDates((now) => !now)}
          start={item.start}
          due={item.due}
          startWords={startWords}
          dueWords={dueWords}
          nameOf={variableLabel}
        />
        {[...new Set(chips)].map((value) => (
          <button
            type="button"
            key={String(value)}
            className="max-w-36 truncate rounded-sm bg-layer-2 px-2 py-1 text-body-xs-medium text-secondary hover:bg-layer-3"
            onClick={() => select(item.n)}
          >
            <bdi>{value}</bdi>
          </button>
        ))}
      </div>
      {dates && (
        <>
          <div className="grid gap-3 ps-10 @[560px]:grid-cols-2">
            <DateRuleControl
              sample={sample}
              item={item.n}
              label={t("pz-templates:editor.start")}
              onSentence={setStartWords}
              value={item.start ?? ""}
              doc={doc}
              disabled={readOnly}
              onChange={(start) => set({ start: start.trim() ? start : undefined })}
            />
            <DateRuleControl
              sample={sample}
              item={item.n}
              label={t("pz-templates:editor.due")}
              onSentence={setDueWords}
              value={item.due ?? ""}
              doc={doc}
              disabled={readOnly}
              onChange={(due) => set({ due: due.trim() ? due : undefined })}
            />
          </div>
          {!readOnly && <ItemSchedule item={item} doc={doc} change={change} />}
        </>
      )}
      {also.length > 0 && (
        <p className="ps-10 text-body-xs-regular text-tertiary">
          {t("pz-templates:editor.also", {
            list: also.map((key) => t(`pz-templates:editor.part.${key}`)).join(t("pz-templates:editor.list_comma")),
          })}
        </p>
      )}
      {problems && (
        <ul id={errorId} className="flex flex-col gap-0.5 ps-10 text-body-xs-regular text-danger-primary">
          {problems.map((problem) => (
            <li key={problem}>{problem}</li>
          ))}
        </ul>
      )}
    </li>
  );
}

type Props = Controls & { doc: TPayload; change: TChange; readOnly: boolean; problems: Map<number, string[]> };

/** The template's work items as an outline: numbered, with sub-items under their parent. */
export function Outline({ doc, change, readOnly, problems, ...controls }: Props) {
  const { t } = useTranslation();
  const [added, setAdded] = useState<number | null>(null);
  const [closed, setClosed] = useState<Set<number>>(() => new Set());
  const toggle = (n: number) =>
    setClosed((prev) => {
      const next = new Set(prev);
      if (next.has(n)) next.delete(n);
      else next.add(n);
      return next;
    });
  const all = outline(itemsOf(doc));
  const parents = new Set(all.map((row) => row.item.parent));
  const hidden = new Set<number>();
  const rows = all.filter(({ item }) => {
    if (item.parent && (closed.has(item.parent) || hidden.has(item.parent))) {
      hidden.add(item.n);
      return false;
    }
    return true;
  });

  const addTop = () => {
    let n = 0;
    change((now) => {
      const next = addItem(now, null);
      n = next.n;
      return next.doc;
    });
    setAdded(n);
  };

  return (
    <section className="@container flex min-w-0 flex-col gap-2" aria-labelledby="pz-template-items">
      <h2 id="pz-template-items" className="text-body-md-medium text-primary">
        {t("pz-templates:editor.items")}
      </h2>
      {rows.length === 0 && (
        <p className="rounded-md border border-subtle p-4 text-body-sm-regular text-secondary">
          {t("pz-templates:editor.no_items")}
        </p>
      )}
      {rows.length > 0 && (
        <ol role="tree" aria-labelledby="pz-template-items" className="flex flex-col">
          {rows.map(({ item, depth }) => (
            <ItemRow
              {...controls}
              hasChildren={parents.has(item.n)}
              collapsed={closed.has(item.n)}
              toggle={toggle}
              key={item.n}
              item={item}
              depth={depth}
              doc={doc}
              change={change}
              readOnly={readOnly}
              problems={problems.get(item.n)}
              focus={added === item.n}
              onAdded={setAdded}
            />
          ))}
        </ol>
      )}
      {!readOnly && (
        <div>
          <Button
            variant="ghost"
            size="md"
            stretch="auto"
            icon={<Icon icon={AddOutline} />}
            label={t("pz-templates:editor.add_item")}
            onClick={addTop}
          />
        </div>
      )}
    </section>
  );
}
