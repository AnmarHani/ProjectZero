// SPDX-License-Identifier: AGPL-3.0-only

import { useState } from "react";
import { Input } from "@makeplane/propel/components/input";
import { AddOutline } from "@makeplane/propel/icons";
import { Row } from "@plane/blocks/layout";
import { useTranslation } from "@plane/i18n";

type Props = {
  isOpen: boolean;
  setIsOpen: (open: boolean) => void;
  /** Says whether the task was saved. The text comes back when it was not. */
  onAdd: (title: string) => Promise<boolean>;
};

/** Plane's add row: press it, type, press Enter, and type the next one. */
export function PersonalTaskAddRow({ isOpen, setIsOpen, onAdd }: Props) {
  const { t } = useTranslation();
  const [title, setTitle] = useState("");

  if (!isOpen)
    return (
      <button
        type="button"
        onClick={() => setIsOpen(true)}
        className="flex w-full cursor-pointer items-center gap-2 bg-layer-transparent px-page-x py-3 outline-none hover:bg-layer-transparent-hover focus-visible:ring-2 focus-visible:ring-accent-strong focus-visible:ring-inset"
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
    <form onSubmit={(event) => void submit(event)}>
      <Row className="flex min-h-12 w-full items-center gap-3 border-b border-subtle bg-surface-1 py-2">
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
        <span className="hidden shrink-0 text-caption-sm-regular text-secondary md:block">
          {t("od-personal:press_enter")}
        </span>
      </Row>
    </form>
  );
}
