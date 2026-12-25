// SPDX-License-Identifier: AGPL-3.0-only

import { useId } from "react";
import type { ReactNode } from "react";
import { Tooltip } from "@makeplane/propel/components/tooltip";
import { Icon } from "@makeplane/propel/components/icon";
import { NewTabArrowOutline } from "@makeplane/propel/icons";
import type { SelectVariant } from "@plane/blocks/select";
import { useTranslation } from "@plane/i18n";
import { cn } from "@plane/utils";
import type { TFormQuestion } from "@/projectzero/components/forms/types";
import { decimalsOf } from "../format";
import type { TFieldValue } from "../types";

/** `true` is the value in one of Plane's property rows, "cell" in a cell of its table. Otherwise it is a field of a form. */
export type TCompact = boolean | "cell";

export type TInputProps = {
  field: TFormQuestion;
  value: TFieldValue | undefined;
  /** In a form with every key. A compact field tells only what is ready to be saved. */
  onChange: (value: TFieldValue) => void;
  disabled?: boolean;
  /** What is wrong with the value, as text. */
  error?: string;
  compact: TCompact;
  id: string;
  /** The name and the help text of the field in the language of the reader. */
  label: string;
  description?: string;
  language: string;
  /** Where the item is or will be. It decides who can be chosen and where work items are looked for. */
  projectId?: string;
  itemId?: string;
};

/** The look of a picker of Plane's in each place. */
export const pickerLook = (compact: TCompact): { variant: SelectVariant; className: string } => {
  if (compact === "cell") return { variant: "table-cell", className: "clickable h-full" };
  return compact
    ? { variant: "select-ghost-md", className: "min-h-8" }
    : { variant: "select-lg", className: "min-h-8 w-full" };
};

/** The text of a code of `pz-fields:error`. */
export const useFieldError = ({ config }: Pick<TFormQuestion, "config">) => {
  const { t } = useTranslation();
  const currency = config?.currency ?? "";
  return (code: string) => t(`pz-fields:error.${code}`, { currency, decimals: decimalsOf(currency) });
};

type FrameProps = Pick<TInputProps, "compact" | "id" | "description" | "error"> & {
  /** Not needed around a control that has the name itself. */
  label?: string;
  required?: boolean;
  children: ReactNode;
};

/** Gives a picker, which has no name of its own, the name of its field, its help text and what is wrong. */
export function FieldFrame({ compact, id, label, description, error, required, children }: FrameProps) {
  const textId = useId();
  const group = { role: label && "group", id, tabIndex: -1, "aria-describedby": error ? textId : undefined };
  const problem = error && (
    <span id={textId} role={compact ? "alert" : undefined} className="text-body-2xs-regular text-danger-primary">
      {error}
    </span>
  );
  if (!compact)
    return (
      <div
        {...group}
        aria-labelledby={`${textId}-label`}
        data-pz-invalid={error ? true : undefined}
        className="flex flex-col gap-1.5 outline-none"
      >
        <span id={`${textId}-label`} className="text-body-xs-medium text-primary">
          {label}
          {required && <span className="text-danger-primary">*</span>}
        </span>
        {description && <span className="text-body-2xs-regular text-tertiary">{description}</span>}
        {children}
        {problem}
      </div>
    );
  return (
    <div
      {...group}
      aria-label={label}
      className={cn("flex w-full min-w-0 flex-col outline-none", compact === "cell" && "relative h-full")}
    >
      {children}
      {problem && (
        <div
          className={cn(
            "flex px-2 pb-1",
            compact === "cell" &&
              "absolute top-full z-10 rounded-md border border-subtle bg-surface-1 p-2 shadow-raised-200"
          )}
        >
          {problem}
        </div>
      )}
    </div>
  );
}

/** Opens what a value points to, in a new tab. It also works where the value cannot be changed. */
export function OpenLink({ href, name }: { href: string; name: string }) {
  const { t } = useTranslation();
  const label = t("pz-fields:open", { name });
  return (
    <Tooltip label={label}>
      <a
        href={href}
        target="_blank"
        rel="noopener noreferrer"
        aria-label={label}
        className="grid size-6 shrink-0 place-items-center rounded-sm text-tertiary outline-none hover:bg-layer-transparent-hover hover:text-primary focus-visible:ring-2 focus-visible:ring-accent-strong"
      >
        <Icon icon={NewTabArrowOutline} size="sm" />
      </a>
    </Tooltip>
  );
}
