// SPDX-License-Identifier: AGPL-3.0-only

import { useMemo } from "react";
import { Tab, Tabs, TabsList } from "@makeplane/propel/components/tabs";
import { useTranslation } from "@plane/i18n";
import { Sentence } from "@/projectzero/i18n/sentence";
import { codeOf, CODES } from "./code";
import type { TCall, TCode } from "./code";
import { CodeBlock } from "./code-block";
import { CopyButton } from "./copy-button";

/** Names of languages are the same in each language. */
const NAMES: Record<TCode, string> = { curl: "curl", python: "Python", javascript: "JavaScript" };

type Props = { call: TCall; code: TCode; onChoose: (code: TCode) => void };

/** The call as code, with what was typed in it. */
export function CodePanel({ call, code, onChoose }: Props) {
  const { t } = useTranslation();
  const text = useMemo(() => codeOf(code, call), [code, call]);
  return (
    <section aria-label={t("pz-api-reference:code.title")} className="flex flex-col gap-2">
      <div className="flex items-center justify-between gap-3">
        <Tabs variant="contained" value={code} onValueChange={(next: TCode) => onChoose(next)}>
          <TabsList aria-label={t("pz-api-reference:code.title")}>
            {CODES.map((each) => (
              <Tab key={each} value={each} label={NAMES[each]} />
            ))}
          </TabsList>
        </Tabs>
        <CopyButton text={text} about={t("pz-api-reference:code.copy")} />
      </div>
      <CodeBlock text={text} language={code} label={NAMES[code]} className="max-h-120" />
      <p className="text-caption-md-regular text-tertiary">
        <Sentence
          id="pz-api-reference:code.token"
          parts={{
            name: (
              <code dir="ltr" className="font-code">
                PROJECTZERO_TOKEN
              </code>
            ),
          }}
        />
      </p>
    </section>
  );
}
