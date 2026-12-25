// SPDX-License-Identifier: AGPL-3.0-only

import { useEffect, useMemo, useRef, useState } from "react";
import { Icon } from "@makeplane/propel/components/icon";
import { Tab, Tabs, TabsList, TabsPanel } from "@makeplane/propel/components/tabs";
import { CopyAsPromptOutline, KeyOutline } from "@makeplane/propel/icons";
import { useTranslation } from "@plane/i18n";
import { AddressLine } from "./address-line";
import { AnswerPanel } from "./answer-panel";
import { briefOf } from "./brief";
import type { TCall, TCode, TTyped } from "./code";
import { CodeBlock } from "./code-block";
import { CodePanel } from "./code-panel";
import { CopyButton } from "./copy-button";
import { Markdown } from "./markdown";
import { aboutOf, isJson, summaryOf } from "./model";
import { plainName } from "./operation-list";
import { ReadPanel } from "./read-panel";
import { serverHere, useReference } from "./reference";
import { answerExample, bodyExample } from "./schema";
import { send } from "./send";
import type { TOutcome } from "./send";
import { TryPanel } from "./try-panel";
import type { TOperation } from "./types";

/** What goes along from one operation to the next: whoever looks at a project goes on to look at its work items. It is
 *  gone when the page is left. */
export type TKept = { token: string; ids: TTyped; code: TCode };

const isId = (name: string) => name.endsWith("_id");

/** The body as a value, or undefined for one that is left out, or null while it is no JSON. */
function parsed(text: string): { value: unknown } | null {
  if (!text.trim()) return { value: undefined };
  try {
    return { value: JSON.parse(text) };
  } catch {
    return null;
  }
}

type Props = { operation: TOperation; kept: TKept; onKeep: (more: Partial<TKept>) => void };

export function OperationPage({ operation, kept, onKeep }: Props) {
  const { t } = useTranslation();
  const { reference, language } = useReference();
  const { shapes, names } = reference;
  const { body, answers, parameters, "x-areas": areas, "x-limited": isLimited } = operation;
  const hasJson = !!body && isJson(body.type);

  const given = useMemo(
    () => (body && hasJson ? (body.example ?? bodyExample(body.schema, shapes)) : undefined),
    [body, hasJson, shapes]
  );
  const givenText = given === undefined ? "" : JSON.stringify(given, null, 2);
  const [mode, setMode] = useState<"read" | "try">("read");
  const [own, setOwn] = useState<TTyped>({});
  const [files, setFiles] = useState<Record<string, File>>({});
  const [text, setText] = useState(givenText);
  // The code keeps the last body that was right while somebody is still typing.
  const [value, setValue] = useState<unknown>(given);
  const [isSending, setIsSending] = useState(false);
  const [outcome, setOutcome] = useState<TOutcome>();
  const left = useRef<AbortController>(undefined);

  useEffect(() => () => left.current?.abort(), []);

  const typed = useMemo(() => {
    const known = parameters.filter((each) => each.in === "path" && isId(each.name));
    return { ...own, ...Object.fromEntries(known.map(({ name }) => [name, kept.ids[name] ?? ""])) };
  }, [own, kept.ids, parameters]);
  const call: TCall = useMemo(
    () => ({ operation, typed, body: hasJson ? value : undefined, server: serverHere() }),
    [operation, typed, hasJson, value]
  );

  const type = (name: string, next: string) =>
    isId(name) && parameters.some((each) => each.in === "path" && each.name === name)
      ? onKeep({ ids: { ...kept.ids, [name]: next } })
      : setOwn({ ...own, [name]: next });
  const write = (next: string) => {
    setText(next);
    const right = parsed(next);
    if (right) setValue(right.value);
  };
  const choose = (name: string, file?: File) => {
    if (!file) return;
    setFiles({ ...files, [name]: file });
    setOwn({ ...own, [name]: file.name });
  };
  const fill = (name: string) => {
    setMode("try");
    // The field is drawn first.
    requestAnimationFrame(() => document.querySelector<HTMLElement>(`[data-slot-of="${CSS.escape(name)}"]`)?.focus());
  };
  const start = async () => {
    left.current = new AbortController();
    const { signal } = left.current;
    setIsSending(true);
    setOutcome(undefined);
    const said = await send(call, kept.token.trim(), files, signal);
    if (signal.aborted) return;
    setOutcome(said);
    setIsSending(false);
  };

  const summary = plainName(summaryOf(operation, language));
  const about = aboutOf(operation, language);
  const example = answers.find(({ schema }) => schema);
  const needs = Object.entries(areas).map(([area, level]) =>
    t(`pz-api-reference:needs.${level}`, { area: names[language][area] })
  );

  return (
    <article className="mx-auto w-full max-w-300 px-page-x py-9 lg:px-12">
      <header className="flex flex-col gap-4">
        <h1 className="max-w-190 text-h4-semibold text-primary">{summary}</h1>
        <AddressLine operation={operation} typed={typed} onFill={fill} />
        {about && (
          <div className="max-w-190 text-body-sm-regular leading-relaxed text-secondary">
            <Markdown>{about}</Markdown>
          </div>
        )}
        <div className="flex gap-2 text-body-xs-regular text-secondary">
          <span className="pt-0.5 text-tertiary">
            <Icon icon={KeyOutline} size="sm" />
          </span>
          <p>
            {needs.length
              ? t("pz-api-reference:needs.these", { areas: needs.join(t("pz-tokens:comma")) })
              : t("pz-api-reference:needs.none")}{" "}
            {t(isLimited ? "pz-api-reference:needs.limited" : "pz-api-reference:needs.not_limited")}
          </p>
        </div>
      </header>
      <div className="mt-6">
        <Tabs variant="contained" value={mode} onValueChange={(next: typeof mode) => setMode(next)}>
          <div className="flex w-full flex-wrap items-center justify-between gap-3 border-b border-subtle pb-4">
            <TabsList aria-label={t("pz-api-reference:mode.label")}>
              <Tab value="read" label={t("pz-api-reference:mode.read")} />
              <Tab value="try" label={t("pz-api-reference:mode.try")} />
            </TabsList>
            <CopyButton
              variant="secondary"
              icon={<Icon icon={CopyAsPromptOutline} />}
              label={t("pz-api-reference:for_assistant")}
              text={() => briefOf(operation, shapes, serverHere())}
            />
          </div>
          <div className="grid w-full items-start gap-x-12 gap-y-8 pt-6 @4xl:grid-cols-[minmax(0,1fr)_minmax(0,29rem)]">
            <div className="min-w-0">
              <TabsPanel value="read">
                <ReadPanel operation={operation} />
              </TabsPanel>
              <TabsPanel value="try">
                <TryPanel
                  operation={operation}
                  typed={typed}
                  onType={type}
                  files={files}
                  onFile={choose}
                  text={text}
                  onText={write}
                  onReset={text === givenText ? undefined : () => write(givenText)}
                  isJsonRight={!!parsed(text)}
                  token={kept.token}
                  onToken={(token) => onKeep({ token })}
                  isSending={isSending}
                  onSend={() => void start()}
                />
              </TabsPanel>
            </div>
            <div className="flex min-w-0 flex-col gap-6 @4xl:sticky @4xl:top-6">
              <div role="status" className="empty:hidden">
                {mode === "try" && outcome && <AnswerPanel outcome={outcome} />}
              </div>
              <CodePanel call={call} code={kept.code} onChoose={(code) => onKeep({ code })} />
              {mode === "read" && example && (
                <section className="flex flex-col gap-2">
                  <h2 className="text-body-xs-medium text-primary">
                    {t("pz-api-reference:answer.example")} <bdi className="text-tertiary">{example.status}</bdi>
                  </h2>
                  <CodeBlock
                    text={JSON.stringify(answerExample(example.schema!, shapes, given), null, 2)}
                    language="json"
                    label={t("pz-api-reference:answer.example")}
                    className="max-h-120"
                  />
                </section>
              )}
            </div>
          </div>
        </Tabs>
      </div>
    </article>
  );
}
