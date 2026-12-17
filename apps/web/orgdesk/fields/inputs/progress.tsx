// SPDX-License-Identifier: AGPL-3.0-only

import type { TInputProps } from "./frame";
import { TypedInput } from "./typed";

/** A whole number is sent as one. Anything else stays as it was typed, so that the reason can be told. */
const read = (typed: string) => (/^\d+$/.test(typed) ? Number(typed) : typed || null);

/** How much is done, from 0 to 100 percent. */
export function ProgressInput(props: TInputProps) {
  return (
    <TypedInput
      {...props}
      read={read}
      inputMode="numeric"
      maxLength={3}
      suffix={<span className="shrink-0 text-tertiary">%</span>}
    />
  );
}
