// Copyright (c) 2023-present Plane Software, Inc. and contributors
// SPDX-License-Identifier: AGPL-3.0-only
// See the LICENSE file for details.

import { useTranslation } from "@plane/i18n";
import type { TFunction } from "./formula.service";

type Props = { functions: TFunction[]; onChoose: (name: string) => void };

export function FunctionList({ functions, onChoose }: Props) {
  const { t } = useTranslation();
  return (
    <details className="rounded-md border border-subtle">
      <summary className="min-h-11 cursor-pointer rounded-md px-3 py-2 text-body-xs-medium text-primary hover:bg-layer-1 focus-visible:ring-2 focus-visible:ring-accent-strong sm:min-h-8">
        {t("pz-field-settings:formula.functions")}
      </summary>
      <ul className="max-h-60 overflow-y-auto border-t border-subtle">
        {functions.map(({ name, signature, help, example }) => (
          <li key={name}>
            <button
              type="button"
              onClick={() => onChoose(name)}
              className="flex w-full cursor-pointer flex-col items-start gap-1 px-3 py-2 text-start break-all hover:bg-layer-1 focus-visible:ring-2 focus-visible:ring-accent-strong focus-visible:ring-inset"
            >
              <code dir="ltr" className="text-primary">
                {signature}
              </code>
              <span className="break-normal">{help}</span>
              <code dir="ltr" className="text-tertiary">
                {example}
              </code>
            </button>
          </li>
        ))}
      </ul>
    </details>
  );
}
