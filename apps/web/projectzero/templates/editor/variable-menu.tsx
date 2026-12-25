/**
 * Copyright (c) 2023-present Plane Software, Inc. and contributors
 * SPDX-License-Identifier: AGPL-3.0-only
 * See the LICENSE file for details.
 */

import { useEffect, useRef, useState } from "react";
import { createPortal } from "react-dom";
import { Icon } from "@makeplane/propel/components/icon";
import { IconButton } from "@makeplane/propel/components/icon-button";
import { AddOutline, BracesOutline } from "@makeplane/propel/icons";
import { useTranslation } from "@plane/i18n";
import type { TVariable } from "@/projectzero/services/template.service";

export const nameOf = (v: TVariable, locale: string) =>
  (locale === "ar" ? v.name.ar || v.name.en : v.name.en || v.name.ar) || v.key;

export const chipClasses =
  "mx-0.5 inline-flex max-w-full items-center rounded-sm bg-accent-subtle px-1 text-body-xs-medium text-accent-primary align-baseline";

export function VariableChip({ variable, size = "sm" }: { variable: TVariable; size?: "sm" | "md" }) {
  const { currentLocale, t } = useTranslation();
  return (
    <span className={chipClasses} title={t("pz-templates:editor.type." + variable.type)} data-size={size}>
      <BracesOutline className="me-1 size-3" aria-hidden="true" />
      <bdi>{nameOf(variable, currentLocale)}</bdi>
    </span>
  );
}

type Props = {
  variables: TVariable[];
  onPick: (key: string) => void;
  onNew: () => void;
  onClose: () => void;
  trigger: DOMRect | null;
  open: (rect: DOMRect) => void;
  label: string;
};

export function VariableMenu({ variables, onPick, onNew, onClose, trigger, open, label }: Props) {
  const { t, currentLocale } = useTranslation();
  const list = useRef<HTMLDivElement>(null);
  const [selected, setSelected] = useState(0);
  useEffect(() => {
    if (!trigger) return;
    setSelected(0);
    const outside = (event: PointerEvent) => {
      if (!list.current?.contains(event.target as Node)) onClose();
    };
    document.addEventListener("pointerdown", outside);
    return () => document.removeEventListener("pointerdown", outside);
  }, [trigger, onClose]);
  useEffect(() => {
    if (trigger) list.current?.querySelectorAll("button")[selected]?.focus({ preventScroll: true });
  }, [trigger, selected]);
  const count = variables.length + 1;
  const height = Math.min(256, count * 40 + 14);
  return (
    <>
      <IconButton
        variant="ghost"
        size="sm"
        aria-label={label}
        aria-haspopup="menu"
        aria-expanded={!!trigger}
        icon={<Icon icon={BracesOutline} />}
        onMouseDown={(e) => e.preventDefault()}
        onClick={(event) => open(event.currentTarget.getBoundingClientRect())}
      />
      {trigger &&
        createPortal(
          <div
            role="menu"
            aria-label={label}
            ref={list}
            className="shadow-lg fixed z-[2000] flex w-64 max-w-[95vw] flex-col overflow-y-auto rounded-lg border border-subtle bg-surface-1 p-1"
            style={{
              maxHeight: height,
              top:
                trigger.bottom + height + 6 > window.innerHeight
                  ? Math.max(6, trigger.top - height - 4)
                  : trigger.bottom + 4,
              insetInlineStart: Math.max(
                6,
                Math.min(
                  window.innerWidth - 264,
                  currentLocale === "ar" ? window.innerWidth - trigger.right : trigger.left
                )
              ),
            }}
            onKeyDown={(event) => {
              if (event.key === "Escape" || event.key === "Tab") onClose();
              else if (event.key === "ArrowDown" || event.key === "ArrowUp") {
                const index = (selected + (event.key === "ArrowDown" ? 1 : -1) + count) % count;
                setSelected(index);
                list.current?.querySelectorAll("button")[index]?.scrollIntoView({ block: "nearest" });
              } else return;
              event.preventDefault();
              event.stopPropagation();
            }}
          >
            {variables.map((v, index) => (
              <button
                key={v.key}
                type="button"
                role="menuitem"
                tabIndex={index === selected ? 0 : -1}
                className="flex min-h-9 items-center justify-between gap-2 rounded-sm px-2 text-start hover:bg-layer-2 focus:bg-layer-2"
                onClick={() => onPick(v.key)}
              >
                <bdi className="truncate text-body-sm-medium">{nameOf(v, currentLocale)}</bdi>
                <span className="shrink-0 text-body-xs-regular text-secondary">
                  {t("pz-templates:editor.type." + v.type)}
                </span>
              </button>
            ))}
            <button
              type="button"
              role="menuitem"
              tabIndex={selected === variables.length ? 0 : -1}
              className="flex min-h-9 items-center gap-2 rounded-sm px-2 text-body-sm-medium text-accent-primary hover:bg-layer-2 focus:bg-layer-2"
              onClick={onNew}
            >
              <AddOutline className="size-4" />
              {t("pz-templates:editor.variable.add")}
            </button>
          </div>,
          document.body
        )}
    </>
  );
}
