// Copyright (c) 2023-present Plane Software, Inc. and contributors
// SPDX-License-Identifier: AGPL-3.0-only
// See the LICENSE file for details.

import { useState } from "react";
import { IconButton } from "@makeplane/propel/components/icon-button";
import { ChevronDownOutline, ChevronRightOutline } from "@makeplane/propel/icons";
import { useTranslation } from "@plane/i18n";
import { cn } from "@plane/utils";
import { useSpeaker } from "./say";
import { partName } from "./sentence";
import { shortly } from "./values";

const HIDDEN = new Set(["_preview", "_cut"]);
const MOST = 50;

/** What went into a step or came out of it, with names that people read. */
export function DataView({ data }: { data: unknown }) {
  const { t } = useTranslation();
  if (data === null || data === undefined || typeof data !== "object")
    return <p className="text-body-xs-regular wrap-anywhere whitespace-pre-wrap text-primary">{String(data ?? "")}</p>;
  const rows = Object.entries(data).filter(([key]) => !HIDDEN.has(key));
  if (!rows.length) return <p className="text-body-xs-regular text-tertiary">{t("pz-flow:data.nothing")}</p>;
  return (
    <>
      <Rows data={data} depth={0} />
      {"_cut" in data && <p className="pt-2 text-caption-md-regular text-tertiary">{t("pz-flow:data.cut")}</p>}
    </>
  );
}

function Rows({ data, depth }: { data: object; depth: number }) {
  const { t } = useTranslation();
  const [isWhole, setIsWhole] = useState(false);
  const all = Object.entries(data).filter(([key]) => !HIDDEN.has(key));
  const rows = isWhole ? all : all.slice(0, MOST);
  return (
    <ul className="flex flex-col">
      {rows.map(([key, value]) => (
        <Row key={key} name={key} value={value} depth={depth} isEntry={Array.isArray(data)} />
      ))}
      {rows.length < all.length && (
        <li>
          <button
            type="button"
            className="rounded-sm py-1 text-caption-md-medium text-accent-primary hover:underline"
            onClick={() => setIsWhole(true)}
          >
            {t("pz-flow:data.more", { n: all.length - rows.length })}
          </button>
        </li>
      )}
    </ul>
  );
}

function Row({ name, value, depth, isEntry }: { name: string; value: unknown; depth: number; isEntry: boolean }) {
  const { t } = useTranslation();
  const speaker = useSpeaker();
  const isDeep = !!value && typeof value === "object" && Object.keys(value).length > 0;
  const [isOpen, setIsOpen] = useState(depth === 0 && isDeep && !Array.isArray(value));
  const label = isEntry ? t("pz-flow:data.entry", { n: Number(name) + 1 }) : partName(name, speaker);
  const short = shortly(value);
  return (
    <li className="border-t border-subtle first:border-t-0">
      <div className="flex min-h-8 items-start gap-2 py-1">
        <bdi
          className="w-2/5 shrink-0 py-0.5 text-body-xs-regular wrap-anywhere text-tertiary"
          style={{ paddingInlineStart: depth * 12 }}
        >
          {label}
        </bdi>
        <bdi
          className={cn(
            "min-w-0 flex-1 py-0.5 text-body-xs-regular wrap-anywhere whitespace-pre-wrap",
            isDeep ? "text-secondary" : "text-primary"
          )}
        >
          {!isDeep && typeof value === "string"
            ? value || "–"
            : short || (Array.isArray(value) ? t("pz-flow:data.none") : "–")}
        </bdi>
        {isDeep && (
          <IconButton
            variant="ghost"
            size="sm"
            aria-expanded={isOpen}
            aria-label={t("pz-flow:values.inside", { name: label })}
            icon={
              isOpen ? (
                <ChevronDownOutline className="size-4" />
              ) : (
                <ChevronRightOutline className="size-4 rtl:-scale-x-100" />
              )
            }
            onClick={() => setIsOpen(!isOpen)}
          />
        )}
      </div>
      {isOpen && isDeep && <Rows data={value} depth={depth + 1} />}
    </li>
  );
}
