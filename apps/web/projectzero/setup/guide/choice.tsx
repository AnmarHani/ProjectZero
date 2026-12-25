// SPDX-License-Identifier: AGPL-3.0-only

import type { ReactNode } from "react";
import { cn } from "@plane/utils";
import { Tick } from "@/projectzero/pictures/parts";

type Props = {
  title: string;
  text?: string;
  icon?: ReactNode;
  isChosen: boolean;
  onChoose: () => void;
  disabled?: boolean;
  /** Whether it is the one answer, or one of many. */
  kind: "one" | "many";
};

/** A card that is an answer. */
export function Choice({ title, text, icon, isChosen, onChoose, disabled, kind }: Props) {
  return (
    <button
      type="button"
      role={kind === "one" ? "radio" : "checkbox"}
      aria-checked={isChosen}
      disabled={disabled}
      onClick={onChoose}
      className={cn(
        "relative flex min-w-0 items-center gap-3 rounded-lg border border-subtle bg-surface-1 p-3.5 pe-9 text-start transition-colors hover:border-strong disabled:opacity-60",
        { "border-accent-strong bg-accent-subtle hover:border-accent-strong": isChosen }
      )}
    >
      {icon}
      <span className="flex min-w-0 flex-col gap-0.5">
        <span className="text-body-sm-medium text-primary">{title}</span>
        {text && <span className="text-caption-md-regular text-tertiary">{text}</span>}
      </span>
      {isChosen && (
        <svg viewBox="-10 -10 20 20" className="pz-arrive absolute end-3 size-4" aria-hidden="true">
          <Tick x={0} y={0} />
        </svg>
      )}
    </button>
  );
}
