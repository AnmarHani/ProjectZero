// SPDX-License-Identifier: AGPL-3.0-only

import { Fragment } from "react";
import { useTranslation } from "@plane/i18n";
import { cn } from "@plane/utils";
import { addressOf } from "./code";
import type { TTyped } from "./code";
import { CopyButton } from "./copy-button";
import { Method } from "./method";
import { BASE } from "./model";
import { serverHere } from "./reference";
import type { TOperation } from "./types";

type Props = { operation: TOperation; typed: TTyped; onFill: (name: string) => void };

/** Method and path. The parts that a caller fills in stand out, take what was typed, and lead to their field. */
export function AddressLine({ operation, typed, onFill }: Props) {
  const { t } = useTranslation();
  const { method, path } = operation;
  return (
    <div dir="ltr" className="flex items-start gap-3 rounded-lg border border-subtle bg-surface-1 py-2.5 ps-4 pe-2.5">
      <p className="min-w-0 flex-1 py-0.5 font-code text-body-sm-regular leading-7 [overflow-wrap:anywhere] text-primary">
        <Method method={method} className="me-3" />
        <span className="text-tertiary">{BASE}</span>
        {path.split(/(\{[^}]+\}|\/)/).map((part, at) => {
          if (part === "/")
            return (
              // oxlint-disable-next-line react/no-array-index-key
              <Fragment key={at}>
                /<wbr />
              </Fragment>
            );
          if (!part.startsWith("{")) return part;
          const name = part.slice(1, -1);
          return (
            <button
              key={name}
              type="button"
              aria-label={t("pz-api-reference:fill", { name })}
              className={cn(
                "cursor-pointer rounded-sm border px-1.5 text-start leading-5 text-accent-primary outline-none hover:border-accent-strong focus-visible:ring-2 focus-visible:ring-accent-strong",
                typed[name] ? "border-accent-subtle bg-accent-subtle" : "border-dashed border-accent-strong"
              )}
              onClick={() => onFill(name)}
            >
              {typed[name] || name}
            </button>
          );
        })}
      </p>
      <div className="pt-1">
        <CopyButton text={() => addressOf(operation, typed, serverHere())} about={t("pz-api-reference:copy_address")} />
      </div>
    </div>
  );
}
