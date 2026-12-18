// SPDX-License-Identifier: AGPL-3.0-only

import { useEffect, useRef, useState } from "react";
import { Button } from "@makeplane/propel/components/button";
import { Icon } from "@makeplane/propel/components/icon";
import { IconButton } from "@makeplane/propel/components/icon-button";
import { Input } from "@makeplane/propel/components/input";
import { Menu, MenuContent, MenuItem, MenuTrigger } from "@makeplane/propel/components/menu";
import { SelectField } from "@makeplane/propel/components/select-field";
import { AddOutline, BracesOutline, DeleteOutline, MoreHorizontalOutline } from "@makeplane/propel/icons";
import { useTranslation } from "@plane/i18n";
import type { TPayload, TVariable } from "@/orgdesk/services/template.service";
import { addItem, changeItem, indent, itemsOf, move, outdent, outline, PRIORITIES, removeItem } from "../draft";
import type { TItem } from "../draft";
import { RuleInput } from "./rule-input";

type TChange = (edit: (now: TPayload) => TPayload) => void;

/** What a work item holds that this page does not change yet, so that nobody wonders where it went. */
const ALSO = [
  "description_html",
  "state",
  "assignees",
  "labels",
  "estimate",
  "type",
  "fields",
  "only_when",
  "cycle",
  "modules",
];

const nameOf = (variable: TVariable, locale: string) =>
  (locale === "ar" ? variable.name.ar || variable.name.en : variable.name.en || variable.name.ar) || variable.key;

/** The list of variables to put into a text where the cursor is, beside the field (design 11.14). */
export function VariableMenu({
  variables,
  onPick,
  disabled,
}: {
  variables: TVariable[];
  onPick: (key: string) => void;
  disabled?: boolean;
}) {
  const { t, currentLocale } = useTranslation();
  return (
    <Menu>
      <MenuTrigger
        render={
          <IconButton
            variant="ghost"
            size="sm"
            disabled={disabled || variables.length === 0}
            aria-label={t("od-templates:editor.put_variable")}
            icon={<Icon icon={BracesOutline} />}
          />
        }
      />
      <MenuContent side="bottom" align="end">
        {variables.map((variable) => (
          <MenuItem key={variable.key} label={nameOf(variable, currentLocale)} onClick={() => onPick(variable.key)} />
        ))}
      </MenuContent>
    </Menu>
  );
}

type RowProps = {
  item: TItem;
  depth: number;
  doc: TPayload;
  change: TChange;
  readOnly: boolean;
  problems?: string[];
  focus: boolean;
  onAdded: (n: number) => void;
};

function ItemRow({ item, depth, doc, change, readOnly, problems, focus, onAdded }: RowProps) {
  const { t } = useTranslation();
  const title = useRef<HTMLInputElement>(null);
  useEffect(() => {
    if (focus) title.current?.focus();
  }, [focus]);
  const set = (part: Partial<TItem>) => change((now) => changeItem(now, item.n, part));
  const putVariable = (key: string) => {
    const at = title.current?.selectionStart ?? item.title.length;
    set({ title: `${item.title.slice(0, at)}{{${key}}}${item.title.slice(at)}` });
  };
  const priority = typeof item.priority === "string" ? item.priority : item.priority ? "var" : "none";
  const also = ALSO.filter((key) => {
    const value = item[key];
    return value !== undefined && value !== null && value !== "" && !(Array.isArray(value) && value.length === 0);
  });
  const errorId = `od-template-item-${item.n}-problems`;

  return (
    <li
      className="flex flex-col gap-2 border-b border-subtle py-3"
      style={{ paddingInlineStart: depth * 24 }}
      aria-label={t("od-templates:editor.item_number", { n: item.n })}
    >
      <div className="flex items-center gap-2">
        <span className="w-8 shrink-0 text-end text-body-xs-medium text-tertiary tabular-nums">{item.n}</span>
        <div className="min-w-0 flex-1">
          <Input
            ref={title}
            size="md"
            dir="auto"
            value={item.title}
            disabled={readOnly}
            maxLength={255}
            placeholder={t("od-templates:editor.title_placeholder", { example: "{{name}}" })}
            aria-label={t("od-templates:editor.title_of", { n: item.n })}
            aria-invalid={problems ? true : undefined}
            aria-describedby={problems ? errorId : undefined}
            onChange={(event) => set({ title: event.target.value })}
          />
        </div>
        <VariableMenu variables={doc.variables} onPick={putVariable} disabled={readOnly} />
        <div className="w-32 shrink-0">
          <SelectField
            size="md"
            aria-label={t("priority")}
            value={priority}
            disabled={readOnly || priority === "var"}
            onValueChange={(value) => set({ priority: value === "none" || !value ? undefined : value })}
            options={[
              ...PRIORITIES.map((key) => ({ value: key, label: t(key) })),
              ...(priority === "var" ? [{ value: "var", label: t("od-templates:editor.priority_variable") }] : []),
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
                  aria-label={t("od-templates:editor.item_menu", { n: item.n })}
                  icon={<Icon icon={MoreHorizontalOutline} />}
                />
              }
            />
            <MenuContent side="bottom" align="end">
              <MenuItem
                icon={<Icon icon={AddOutline} />}
                label={t("od-templates:editor.add_sub_item")}
                onClick={() => {
                  let added = 0;
                  change((now) => {
                    const { doc: next, n } = addItem(now, item.n);
                    added = n;
                    return next;
                  });
                  onAdded(added);
                }}
              />
              <MenuItem label={t("od-templates:editor.indent")} onClick={() => change((now) => indent(now, item.n))} />
              <MenuItem
                label={t("od-templates:editor.outdent")}
                onClick={() => change((now) => outdent(now, item.n))}
              />
              <MenuItem
                label={t("od-templates:editor.move_up")}
                onClick={() => change((now) => move(now, item.n, -1))}
              />
              <MenuItem
                label={t("od-templates:editor.move_down")}
                onClick={() => change((now) => move(now, item.n, 1))}
              />
              <MenuItem
                variant="danger"
                icon={<Icon icon={DeleteOutline} />}
                label={t("od-templates:editor.delete_item")}
                onClick={() => change((now) => removeItem(now, item.n))}
              />
            </MenuContent>
          </Menu>
        )}
      </div>
      <div className="grid gap-3 ps-10 @[560px]:grid-cols-2">
        <RuleInput
          label={t("od-templates:editor.start")}
          value={item.start ?? ""}
          doc={doc}
          disabled={readOnly}
          onChange={(start) => set({ start: start.trim() ? start : undefined })}
        />
        <RuleInput
          label={t("od-templates:editor.due")}
          value={item.due ?? ""}
          doc={doc}
          disabled={readOnly}
          onChange={(due) => set({ due: due.trim() ? due : undefined })}
        />
      </div>
      {also.length > 0 && (
        <p className="ps-10 text-body-xs-regular text-tertiary">
          {t("od-templates:editor.also", {
            list: also.map((key) => t(`od-templates:editor.part.${key}`)).join(t("od-templates:editor.list_comma")),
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

type Props = { doc: TPayload; change: TChange; readOnly: boolean; problems: Map<number, string[]> };

/** The template's work items as an outline: numbered, with sub-items under their parent (design 11.14). */
export function Outline({ doc, change, readOnly, problems }: Props) {
  const { t } = useTranslation();
  const [added, setAdded] = useState<number | null>(null);
  const rows = outline(itemsOf(doc));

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
    <section className="flex min-w-0 flex-col gap-2" aria-labelledby="od-template-items">
      <h2 id="od-template-items" className="text-body-md-medium text-primary">
        {t("od-templates:editor.items")}
      </h2>
      {rows.length === 0 && (
        <p className="rounded-md border border-subtle p-4 text-body-sm-regular text-secondary">
          {t("od-templates:editor.no_items")}
        </p>
      )}
      {rows.length > 0 && (
        <ol className="flex flex-col">
          {rows.map(({ item, depth }) => (
            <ItemRow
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
            label={t("od-templates:editor.add_item")}
            onClick={addTop}
          />
        </div>
      )}
    </section>
  );
}
