// SPDX-License-Identifier: AGPL-3.0-only

import { useState } from "react";
import { Input } from "@makeplane/propel/components/input";
import { AddOutline } from "@makeplane/propel/icons";
import { useTranslation } from "@plane/i18n";
import { cn } from "@plane/utils";

type Props = {
  isOpen: boolean;
  setIsOpen: (open: boolean) => void;
  /** Says whether the task was saved. The text comes back when it was not. */
  onAdd: (title: string) => Promise<boolean>;
  isOnBoard?: boolean;
  /** Says that Enter adds it. Off where there is no room beside the field. */
  hasHint?: boolean;
};

/** Plane's way to add: press it, type, press Enter, and type the next one. A row in the list, a card on the board. */
export function PersonalTaskAdd({ isOpen, setIsOpen, onAdd, isOnBoard = false, hasHint = true }: Props) {
  const { t } = useTranslation();
  const [title, setTitle] = useState("");

  if (!isOpen)
    return (
      <button
        type="button"
        onClick={() => setIsOpen(true)}
        className={cn(
          "flex w-full shrink-0 cursor-pointer items-center gap-2 outline-none hover:bg-layer-transparent-hover focus-visible:ring-2 focus-visible:ring-accent-strong focus-visible:ring-inset",
          isOnBoard ? "rounded-lg px-2 py-1" : "px-page-x py-3"
        )}
      >
        <AddOutline className="h-3.5 w-3.5" aria-hidden="true" />
        <span className="text-body-xs-medium">{t("od-personal:add")}</span>
      </button>
    );

  const submit = async (event: React.FormEvent) => {
    event.preventDefault();
    const text = title.trim();
    if (!text) return;
    setTitle("");
    if (!(await onAdd(text))) setTitle((typed) => typed || text);
  };

  return (
    <form
      onSubmit={(event) => void submit(event)}
      className={
        isOnBoard
          ? "m-1 flex shrink-0 flex-col gap-2 rounded-sm bg-layer-2 p-3 shadow-raised-200"
          : "flex min-h-12 w-full items-center gap-3 border-b border-subtle bg-surface-1 px-page-x py-2"
      }
    >
      <Input
        // The person has just pressed the button that this field replaces.
        // oxlint-disable-next-line jsx_a11y/no-autofocus
        autoFocus
        size="md"
        type="text"
        autoComplete="off"
        maxLength={255}
        aria-label={t("od-personal:title")}
        placeholder={t("od-personal:title")}
        value={title}
        onChange={(event) => setTitle(event.target.value)}
        onKeyDown={(event) => event.key === "Escape" && setIsOpen(false)}
        onBlur={() => !title.trim() && setIsOpen(false)}
      />
      {hasHint && (
        <span className={cn("shrink-0 text-caption-sm-regular text-secondary", { "hidden md:block": !isOnBoard })}>
          {t("od-personal:press_enter")}
        </span>
      )}
    </form>
  );
}
