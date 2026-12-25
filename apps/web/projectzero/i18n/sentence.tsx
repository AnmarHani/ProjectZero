// SPDX-License-Identifier: AGPL-3.0-only

import type { ReactNode } from "react";
import { useTranslation } from "@plane/i18n";

/** Stands around the name of a part until the part takes its place. Nobody types it. */
const MARK = "⁣";

/** A text of the catalogue with a link, a date or a name in bold in it: each language puts `parts` where they belong.
 *  They are isolated, so that a Latin name at the start does not turn an Arabic sentence round. */
export function Sentence({
  id,
  parts,
  values,
}: {
  id: string;
  parts: Record<string, ReactNode>;
  values?: Record<string, unknown>;
}) {
  const { t } = useTranslation();
  const marked = Object.fromEntries(Object.keys(parts).map((name) => [name, `${MARK}${name}${MARK}`]));
  return (
    <>
      {t(id, { ...values, ...marked })
        .split(MARK)
        .map((piece, i) => (i % 2 ? <bdi key={piece}>{parts[piece]}</bdi> : piece))}
    </>
  );
}
