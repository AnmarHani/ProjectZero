// SPDX-License-Identifier: AGPL-3.0-only

import { Popover, PopoverBody, PopoverContent, PopoverTrigger } from "@makeplane/propel/components/popover";
import { Button } from "@makeplane/propel/components/button";
import { Icon } from "@makeplane/propel/components/icon";
import { AddOutline } from "@makeplane/propel/icons";
import { useTranslation } from "@plane/i18n";
import { cn } from "@plane/utils";
import { GripRow } from "@/projectzero/components/grip-row";
import { Shape } from "../shapes";
import type { TItem, TItemType } from "../types";
import { TypePicker } from "./type-picker";

type Props = {
  items: TItem[];
  selected: string | null;
  wrong: Set<string>;
  onSelect: (id: string | null) => void;
  onMove: (from: number, to: number) => void;
  onAdd: (type: TItemType) => void;
};

/** All questions in short. Here a long form is put in order. */
export function Outline({ items, selected, wrong, onSelect, onMove, onAdd }: Props) {
  const { t } = useTranslation();
  return (
    <nav aria-label={t("pz-questionnaires:edit.outline")} className="flex h-full flex-col">
      <div className="vertical-scrollbar min-h-0 flex-1 overflow-y-auto p-2">
        <button
          type="button"
          aria-current={selected === null || undefined}
          className={cn(
            "mb-1 flex min-h-9 w-full cursor-pointer items-center rounded-md ps-7 pe-2 text-start text-body-sm-medium text-primary outline-none hover:bg-layer-transparent-hover focus-visible:ring-2 focus-visible:ring-accent-strong",
            selected === null && "bg-accent-subtle"
          )}
          onClick={() => onSelect(null)}
        >
          {t("pz-questionnaires:edit.whole_form")}
        </button>
        {items.map((item, at) => (
          <GripRow
            key={item.id}
            listId="pz-form-questions"
            index={at}
            onDrop={(from, edge) => {
              const before = at + (edge === "bottom" ? 1 : 0);
              onMove(from, from < before ? before - 1 : before);
            }}
          >
            <button
              type="button"
              data-outline={item.id}
              aria-current={selected === item.id || undefined}
              className={cn(
                "flex min-h-9 min-w-0 flex-1 cursor-pointer items-center gap-2.5 rounded-md px-2 text-start text-body-sm-regular outline-none hover:bg-layer-transparent-hover focus-visible:ring-2 focus-visible:ring-accent-strong",
                selected === item.id ? "bg-accent-subtle text-primary" : "text-secondary",
                item.type === "section" && "font-semibold text-primary"
              )}
              onClick={() => onSelect(item.id)}
            >
              <Shape type={item.type} className="size-4 text-accent-primary" />
              <span className="min-w-0 flex-1 truncate">
                {item.title || <span className="text-placeholder">{t(`pz-questionnaires:type.${item.type}`)}</span>}
              </span>
              {wrong.has(item.id) && (
                <span
                  role="img"
                  aria-label={t("pz-questionnaires:edit.unfinished")}
                  className="size-2 shrink-0 rounded-full bg-danger-primary"
                />
              )}
            </button>
          </GripRow>
        ))}
      </div>
      <div className="flex items-center justify-between gap-2 border-t border-subtle p-2">
        <TypePicker
          onPick={onAdd}
          trigger={
            <Button
              variant="secondary"
              size="md"
              stretch="auto"
              icon={<Icon icon={AddOutline} />}
              label={t("pz-questionnaires:edit.add")}
            />
          }
        />
        <Keys />
      </div>
    </nav>
  );
}

const KEYS = [
  ["add", "Ctrl", "Enter"],
  ["move", "Alt", "↑ ↓"],
  ["copy", "Ctrl", "D"],
  ["undo", "Ctrl", "Z"],
  ["redo", "Ctrl", "Shift", "Z"],
];

function Keys() {
  const { t } = useTranslation();
  return (
    <Popover>
      <PopoverTrigger
        render={<Button variant="ghost" size="md" stretch="auto" label={t("pz-questionnaires:keys.title")} />}
      />
      <PopoverContent side="top" align="start">
        <PopoverBody>
          <dl className="grid grid-cols-[1fr_auto] items-center gap-x-8 gap-y-2 text-body-sm-regular text-primary">
            {KEYS.map(([name, ...keys]) => (
              <div key={name} className="contents">
                <dt>{t(`pz-questionnaires:keys.${name}`)}</dt>
                <dd dir="ltr" className="flex gap-1">
                  {keys.map((key) => (
                    <kbd
                      key={key}
                      className="rounded-sm border border-subtle px-1.5 text-body-xs-medium text-secondary"
                    >
                      {key}
                    </kbd>
                  ))}
                </dd>
              </div>
            ))}
          </dl>
        </PopoverBody>
      </PopoverContent>
    </Popover>
  );
}
