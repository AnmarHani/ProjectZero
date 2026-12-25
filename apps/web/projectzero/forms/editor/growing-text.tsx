// SPDX-License-Identifier: AGPL-3.0-only

import type { ComponentProps, KeyboardEvent, ReactNode } from "react";
import { cn } from "@plane/utils";

type Props = Omit<ComponentProps<"textarea">, "onChange"> & {
  value: string;
  onChange: (value: string) => void;
  /** Enter does something else than a new line, because there is only one. */
  onEnter?: () => void;
  /** Stands behind the last word. */
  end?: ReactNode;
};

/** A text that is written where it will stand, in the letters it will have. */
export function GrowingText({ value, onChange, onEnter, end, className, onKeyDown, ...props }: Props) {
  const keys = (event: KeyboardEvent<HTMLTextAreaElement>) => {
    onKeyDown?.(event);
    if (!onEnter || event.key !== "Enter" || event.ctrlKey || event.metaKey || event.nativeEvent.isComposing) return;
    event.preventDefault();
    onEnter();
  };
  return (
    <span className={cn("-mx-1.5 grid", className)}>
      {/* The same text again, which gives the field its height. */}
      <span
        aria-hidden
        className="pointer-events-none invisible col-start-1 row-start-1 px-1.5 [overflow-wrap:anywhere] whitespace-pre-wrap"
      >
        {value || props.placeholder}
        {end ? <span className="visible">{end}</span> : "\u200b"}
      </span>
      <textarea
        rows={1}
        className="col-start-1 row-start-1 size-full resize-none overflow-hidden rounded-md bg-transparent px-1.5 [overflow-wrap:anywhere] outline-none placeholder:text-current! placeholder:opacity-60 hover:bg-current/5 focus:bg-current/5"
        value={value}
        onChange={({ target }) => onChange(onEnter ? target.value.replace(/\s*\n\s*/g, " ") : target.value)}
        onKeyDown={keys}
        {...props}
      />
    </span>
  );
}

/** Puts the cursor there once it is drawn. */
export const focusSoon = (selector: string) =>
  requestAnimationFrame(() => {
    const field = document.querySelector<HTMLElement>(selector);
    field?.focus({ preventScroll: true });
    field?.scrollIntoView({ block: "nearest" });
  });
