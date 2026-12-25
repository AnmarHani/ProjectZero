// SPDX-License-Identifier: AGPL-3.0-only

import { problemOf } from "@/projectzero/components/forms/validate";
import { OpenLink } from "./frame";
import type { TInputProps } from "./frame";
import { TypedInput } from "./typed";

/** A web address. A good one can be opened. */
export function LinkInput(props: TInputProps) {
  const { field, value } = props;
  const href = typeof value === "string" && !problemOf({ ...field, required: true }, value) ? value.trim() : null;
  return (
    <TypedInput {...props} inputMode="url" maxLength={2000} suffix={href && <OpenLink href={href} name={href} />} />
  );
}
