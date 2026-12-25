// SPDX-License-Identifier: AGPL-3.0-only

import { problemOf } from "@/projectzero/components/forms/validate";
import { isEmptyValue } from "../format";
import { useFieldError } from "./frame";
import type { TInputProps } from "./frame";
import { TypedInput } from "./typed";

/** An amount with the code of its currency after it. Nothing that was typed is rounded. */
export function MoneyInput(props: TInputProps) {
  const errorText = useFieldError(props.field);
  // Whoever types a third decimal hears of it at once and not only when the form is sent.
  const isTooFine = problemOf(props.field, props.value) === "too_many_decimals";
  return (
    <TypedInput
      {...props}
      error={isTooFine ? errorText("too_many_decimals") : props.error}
      inputMode="decimal"
      // Where an empty value says "None", a currency after it would read as part of it.
      suffix={
        (!props.compact || !isEmptyValue(props.value)) && (
          <span className="shrink-0 text-tertiary">{props.field.config?.currency}</span>
        )
      }
    />
  );
}
