// Copyright (c) 2023-present Plane Software, Inc. and contributors
// SPDX-License-Identifier: AGPL-3.0-only
// See the LICENSE file for details.

import { useEffect, useId, useRef, useState } from "react";
import useSWR from "swr";
import { Button } from "@makeplane/propel/components/button";
import { TextArea, TextAreaGroup } from "@makeplane/propel/elements/text-area";
import { AlertOctagonOutline } from "@makeplane/propel/icons";
import { CircularBarSpinner } from "@plane/blocks/spinner";
import { useTranslation } from "@plane/i18n";
import { cn } from "@plane/utils";
import { useProject } from "@/hooks/store/use-project";
import { useUser } from "@/hooks/store/user";
import { displayValue } from "@/projectzero/fields/format";
import type { TItemValue } from "@/projectzero/fields/types";
import { useFields } from "@/projectzero/fields/use-fields";
import { isolated, label } from "@/projectzero/i18n/label";
import type { TPlace } from "@/projectzero/services/access.service";
import type { TPzError } from "@/projectzero/services/pz-api.service";
import { checkLater } from "./check-later";
import { formulaService } from "./formula.service";
import type { TCheck } from "./formula.service";
import { FunctionList } from "./function-list";
import { encode, inBraces, namedFields, toIds, toNames } from "./names";
import { SamplePicker } from "./sample-picker";
import { insert, suggest, wordAt } from "./suggest";

type Props = {
  value: string;
  onChange: (source: string) => void;
  scope: TPlace;
  fieldId?: string;
  projectId?: string;
  onChecked?: (source: string | null) => void;
  saveError?: string;
};

const excluded = new Set(["person", "people", "department", "labels", "file", "files", "relation"]);

export function ProjectZeroFormulaEditor({ value, onChange, scope, fieldId, projectId, onChecked, saveError }: Props) {
  const { t, currentLocale } = useTranslation();
  const { data: user } = useUser();
  const { getProjectById } = useProject();
  const { fields, isLoading, error, reload } = useFields(scope);
  const catalogue = useSWR(["pz-formula-functions", currentLocale], formulaService.catalogue);
  const id = useId();
  const input = useRef<HTMLTextAreaElement>(null);
  const [sample, setSample] = useState<TItemValue | null>(null);
  const [word, setWord] = useState<ReturnType<typeof wordAt>>();
  const [index, setIndex] = useState(0);
  const [answer, setAnswer] = useState<TCheck>();
  const [failure, setFailure] = useState<TPzError>();
  const [retry, setRetry] = useState(0);
  const [slow, setSlow] = useState(false);
  const [draft, setDraft] = useState<{ source: string; text: string; context: string }>();
  const project = projectId ?? ("project" in scope ? scope.project : undefined);
  const projectName = project && getProjectById(project)?.identifier;
  const references = [
    ...fields
      .filter((field) => !excluded.has(field.type))
      .map((field) => ({
        id: field.id,
        name: label(field.name, currentLocale),
        scope:
          field.scope.kind === "organization"
            ? t("pz-field-settings:used_in.organization")
            : projectName || t("pz-field-settings:used_in.project"),
      })),
    ...(catalogue.data?.built_ins ?? []).map(({ key, name }) => ({
      id: key,
      name,
      scope: t("pz-field-settings:formula.builtin"),
    })),
  ];

  // Do not rewrite partially typed names or move the caret when the parent echoes the ID source.
  const context = JSON.stringify([scope, currentLocale]);
  const text = draft?.source === value && draft.context === context ? draft.text : toNames(value, references);
  const { source, selection } = encode(text, references);
  const ready = !!catalogue.data && !isLoading && !error;
  const selected = sample?.id;
  useEffect(() => {
    onChecked?.(null);
    setAnswer(undefined);
    setFailure(undefined);
    setSlow(false);
    if (!ready || !source.trim()) return;
    return checkLater(
      (signal) => formulaService.check({ source, scope, field_id: fieldId, sample_item: selected }, signal),
      (result) => {
        setAnswer(result);
        onChecked?.(result.ok ? source : null);
      },
      setFailure,
      () => setSlow(true)
    );
  }, [source, text, fieldId, selected, scope, currentLocale, retry, ready, onChecked]);

  const functions = catalogue.data?.functions ?? [];
  const names = namedFields(references).map((field) => field.name);
  const choices = word
    ? suggest(
        word,
        names,
        functions.map((fn) => fn.name)
      )
    : [];
  const active = choices[index] ? index : 0;
  const optionId = choices.length ? `${id}-option-${active}` : undefined;
  useEffect(() => {
    if (optionId) document.getElementById(optionId)?.scrollIntoView({ block: "nearest" });
  }, [optionId]);

  if (!ready) {
    const unavailable = error || catalogue.error;
    return unavailable ? (
      <div role="alert" className="flex flex-wrap items-center gap-2">
        {t("pz-field-settings:formula.load_failed")}
        <Button
          type="button"
          size="sm"
          stretch="auto"
          variant="secondary"
          label={t("common.retry")}
          onClick={() => {
            reload();
            void catalogue.mutate();
          }}
        />
      </div>
    ) : (
      <CircularBarSpinner height="16px" width="16px" />
    );
  }

  function write(next: string, caret?: number) {
    const nextSource = toIds(next, references);
    if (next !== text) {
      onChecked?.(null);
      setAnswer(undefined);
      setDraft({ text: next, source: nextSource, context });
      onChange(nextSource);
    }
    setWord(caret === undefined ? undefined : wordAt(next, caret));
    setIndex(0);
  }

  function choose(name: string, kind: "function" | "field") {
    const element = input.current;
    if (!element) return;
    const range = word?.kind === kind ? word : { kind, start: element.selectionStart, end: element.selectionEnd };
    const next = insert(text, range, name);
    write(next.text);
    requestAnimationFrame(() => {
      element.focus();
      element.setSelectionRange(next.caret, next.caret);
    });
  }

  const problem = answer?.errors.find((issue) => issue.code !== "no_calendar");
  const warning = [...(answer?.warnings ?? []), ...(answer?.errors ?? [])].some(
    (issue) => issue.code === "no_calendar"
  );
  const message =
    saveError || problem?.message || (failure && (failure.message || t("pz-field-settings:formula.check_failed")));
  const resultType = answer?.result_type;
  const [kind, currency] = resultType?.split(":") ?? [];
  const result = answer?.sample_result;
  const sampleText =
    result &&
    (result.message ||
      displayValue(
        { type: "formula", config: { result_type: resultType ?? undefined }, options: [] },
        result.value,
        currentLocale,
        user?.user_timezone ?? "UTC"
      ));
  return (
    <>
      <div className="[&_textarea]:font-mono flex min-w-0 flex-col gap-1.5">
        <label htmlFor={id} className="text-body-xs-medium text-primary">
          {t("pz-field-settings:type.formula")}
        </label>
        <TextAreaGroup>
          <TextArea
            id={id}
            ref={input}
            surface="field"
            size="lg"
            rows={3}
            dir="ltr"
            spellCheck={false}
            autoCapitalize="off"
            autoCorrect="off"
            aria-invalid={!!message}
            aria-autocomplete="list"
            aria-controls={optionId ? `${id}-list` : undefined}
            aria-activedescendant={optionId}
            aria-describedby={`${id}-hint ${id}-status`}
            placeholder={`ROUND(${inBraces(t("pz-field-settings:formula.example"))} * 1.15, 2)`}
            value={text}
            onChange={({ currentTarget: target }) => write(target.value, target.selectionStart)}
            onBlur={() => setWord(undefined)}
            onClick={({ currentTarget: target }) => {
              setIndex(0);
              setWord(target.selectionEnd === target.selectionStart ? wordAt(text, target.selectionStart) : undefined);
            }}
            onKeyDown={(event) => {
              if (!word || event.nativeEvent.isComposing) return;
              if (!choices.length || !["ArrowDown", "ArrowUp", "Enter", "Escape"].includes(event.key)) {
                setWord(undefined);
                return;
              }
              event.preventDefault();
              event.stopPropagation();
              if (event.key === "Escape") setWord(undefined);
              else if (event.key === "Enter") choose(choices[active], word.kind);
              else setIndex((active + (event.key === "ArrowDown" ? 1 : -1) + choices.length) % choices.length);
            }}
          />
        </TextAreaGroup>
        {word && choices.length > 0 && (
          <div
            id={`${id}-list`}
            role="listbox"
            aria-label={t(`pz-field-settings:formula.${word.kind === "field" ? "fields" : "functions"}`)}
            className="max-h-40 overflow-auto rounded-md border border-subtle bg-surface-1 p-1 shadow-raised-200"
          >
            {choices.map((name, at) => (
              <button
                type="button"
                tabIndex={-1}
                key={name}
                id={`${id}-option-${at}`}
                role="option"
                aria-selected={active === at}
                onMouseDown={(event) => event.preventDefault()}
                onClick={() => choose(name, word.kind)}
                className={cn(
                  "flex min-h-11 w-full cursor-pointer items-center rounded-sm px-2 py-1 break-all hover:bg-layer-1 sm:min-h-8",
                  active === at && "bg-accent-subtle text-primary"
                )}
              >
                <bdi>{name}</bdi>
              </button>
            ))}
          </div>
        )}
        <p id={`${id}-hint`} className="text-body-2xs-regular text-tertiary">
          {t("pz-field-settings:formula.hint", { brace: isolated("{") })}
        </p>
      </div>
      <div
        id={`${id}-status`}
        role="status"
        aria-live="polite"
        aria-atomic="true"
        className="flex flex-wrap items-center gap-2"
      >
        {message ? (
          <>
            <span className="flex items-start gap-1.5 text-danger-primary">
              <AlertOctagonOutline aria-hidden className="size-4 shrink-0" />
              {message}
            </span>
            {failure && (
              <Button
                type="button"
                size="sm"
                stretch="auto"
                variant="secondary"
                label={t("common.retry")}
                onClick={() => setRetry(retry + 1)}
              />
            )}
            {problem && (
              <Button
                type="button"
                size="sm"
                stretch="auto"
                variant="secondary"
                label={t("pz-field-settings:formula.show")}
                onClick={() => {
                  input.current?.focus();
                  input.current?.setSelectionRange(...selection(problem));
                }}
              />
            )}
          </>
        ) : answer?.ok && resultType ? (
          <>
            <span className="text-body-xs-medium text-primary">
              {t("pz-field-settings:formula.type", { type: t(`pz-field-settings:type.${kind}`) })}{" "}
              {currency && <bdi>{currency}</bdi>}
            </span>
            {sample && (
              <span className="break-words">
                {sampleText
                  ? t("pz-field-settings:formula.sample", { value: isolated(sampleText) })
                  : t("pz-field-settings:formula.no_sample")}
              </span>
            )}
          </>
        ) : (
          slow && <CircularBarSpinner height="16px" width="16px" />
        )}
        {warning && <span>{t("pz-field-settings:formula.no_calendar")}</span>}
      </div>
      <div className="flex flex-wrap gap-1">
        <span className="flex items-center pe-1 text-body-xs-medium text-primary">
          {t("pz-field-settings:formula.fields")}
        </span>
        {names.map((name) => (
          <button
            key={name}
            type="button"
            onClick={() => choose(name, "field")}
            className="min-h-11 cursor-pointer rounded-md border border-subtle px-2 break-all hover:bg-layer-1 focus-visible:ring-2 focus-visible:ring-accent-strong sm:min-h-7"
          >
            <bdi>{name}</bdi>
          </button>
        ))}
      </div>
      <FunctionList functions={functions} onChoose={(name) => choose(name, "function")} />
      {project && <SamplePicker projectId={project} value={sample} onChange={setSample} />}
    </>
  );
}
