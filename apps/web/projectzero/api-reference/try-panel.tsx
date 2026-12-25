// SPDX-License-Identifier: AGPL-3.0-only

import { useEffect, useRef, useState } from "react";
import type { FormEvent, ReactNode } from "react";
import Link from "next/link";
import { Banner } from "@makeplane/propel/components/banner";
import { Button } from "@makeplane/propel/components/button";
import { InputField } from "@makeplane/propel/components/input-field";
import { SelectField } from "@makeplane/propel/components/select-field";
import { TextAreaField } from "@makeplane/propel/components/text-area-field";
import { ConfirmDialog } from "@plane/blocks/dialog";
import { useTranslation } from "@plane/i18n";
import { Sentence } from "@/projectzero/i18n/sentence";
import { pathOf } from "./code";
import type { TTyped } from "./code";
import { FoundIn } from "./fields";
import { Markdown } from "./markdown";
import { aboutOf, BASE, changes, isJson } from "./model";
import { serverHere, useReference } from "./reference";
import { kindOf, PLACEHOLDER } from "./schema";
import { isToken } from "./send";
import type { TOperation, TSchema } from "./types";

/** In a list of choices, for a parameter that is not sent. */
const NOT_SENT = "";

type ValueProps = {
  name: string;
  schema: TSchema;
  isRequired: boolean;
  value: string;
  onChange: (value: string) => void;
  hint?: ReactNode;
  error?: string;
};

function ValueField({ name, schema, isRequired, value, onChange, hint, error }: ValueProps) {
  const { t } = useTranslation();
  const options = schema.enum?.map(String) ?? (schema.type === "boolean" ? ["true", "false"] : undefined);
  if (options)
    return (
      <SelectField
        size="lg"
        label={name}
        required={isRequired}
        hint={hint}
        error={error}
        options={[
          ...(isRequired ? [] : [{ value: NOT_SENT, label: t("pz-api-reference:try.not_sent") }]),
          ...options.map((option) => ({ value: option, label: option })),
        ]}
        value={value}
        onValueChange={(next) => onChange(next ?? NOT_SENT)}
      />
    );
  return (
    <InputField
      size="lg"
      orientation="vertical"
      dir="ltr"
      autoComplete="off"
      spellCheck={false}
      label={name}
      required={isRequired}
      placeholder={t(`pz-api-reference:kind.one.${kindOf(schema)}`)}
      hint={hint}
      error={error}
      value={value}
      onChange={(event) => onChange(event.target.value)}
      data-slot-of={name}
    />
  );
}

function FileField({
  name,
  isRequired,
  file,
  error,
  onChange,
}: {
  name: string;
  isRequired: boolean;
  file?: File;
  error?: string;
  onChange: (file?: File) => void;
}) {
  const { t } = useTranslation();
  const input = useRef<HTMLInputElement>(null);
  return (
    <div role="group" aria-label={name} className="flex flex-col gap-1.5">
      <span className="text-body-xs-medium text-primary">
        {name}
        {isRequired && <span className="text-danger-primary">*</span>}
      </span>
      <div className="flex flex-wrap items-center gap-3">
        <input
          ref={input}
          type="file"
          className="hidden"
          aria-label={name}
          onChange={(event) => onChange(event.target.files?.[0])}
        />
        <Button
          variant="secondary"
          size="md"
          stretch="auto"
          label={t(file ? "pz-api-reference:try.other_file" : "pz-api-reference:try.file")}
          data-invalid={error ? "" : undefined}
          onClick={() => input.current?.click()}
        />
        {file && <bdi className="min-w-0 text-body-xs-regular break-all text-secondary">{file.name}</bdi>}
      </div>
      {error && (
        <p role="alert" className="text-caption-md-regular text-danger-primary">
          {error}
        </p>
      )}
    </div>
  );
}

type Props = {
  operation: TOperation;
  typed: TTyped;
  onType: (name: string, value: string) => void;
  files: Record<string, File>;
  onFile: (name: string, file?: File) => void;
  /** The body as text, while it is written. */
  text: string;
  onText: (text: string) => void;
  onReset?: () => void;
  isJsonRight: boolean;
  token: string;
  onToken: (token: string) => void;
  isSending: boolean;
  onSend: () => void;
};

/** The call as a form. Nothing of it is kept anywhere but in this page. */
export function TryPanel({
  operation,
  typed,
  onType,
  files,
  onFile,
  text,
  onText,
  onReset,
  isJsonRight,
  token,
  onToken,
  isSending,
  onSend,
}: Props) {
  const { t } = useTranslation();
  const { language } = useReference();
  const form = useRef<HTMLFormElement>(null);
  const [tries, setTries] = useState(0);
  const [isAsking, setIsAsking] = useState(false);
  const { method, parameters, body } = operation;
  const isForm = !!body && !isJson(body.type);
  const isDeleting = method === "DELETE";
  const placeholder = !isForm && body ? PLACEHOLDER.exec(text)?.[0] : undefined;

  const problems: Record<string, string | undefined> = {
    token: !isToken(token.trim())
      ? t(token ? "pz-api-reference:try.no_token" : "pz-api-reference:try.token_needed")
      : undefined,
    body: !isJsonRight
      ? t("pz-api-reference:try.not_json")
      : placeholder && t("pz-api-reference:try.placeholder", { name: placeholder }),
  };
  for (const { name, required } of parameters)
    if (required && !typed[name]) problems[`parameter ${name}`] = t("pz-api-reference:try.needed");
  if (isForm)
    for (const name of body.schema.required ?? [])
      if (!typed[name]) problems[`form ${name}`] = t("pz-api-reference:try.needed");
  const problemOf = (key: string) => (tries ? problems[key] : undefined);

  // To the first thing that is missing, each time that somebody tries to send.
  useEffect(() => {
    if (tries)
      form.current
        ?.querySelector<HTMLElement>(":is(input, textarea, button):is([aria-invalid=true], [data-invalid])")
        ?.focus();
  }, [tries]);

  const submit = (event: FormEvent) => {
    event.preventDefault();
    if (isSending) return;
    if (Object.values(problems).some(Boolean)) return setTries(tries + 1);
    setTries(0);
    if (isDeleting) setIsAsking(true);
    else onSend();
  };

  return (
    <form ref={form} noValidate onSubmit={submit} className="flex flex-col gap-6">
      {changes(operation) && (
        <Banner
          variant={isDeleting ? "danger" : "warning"}
          placement="inline"
          title={t(isDeleting ? "pz-api-reference:try.deletes" : "pz-api-reference:try.real")}
          description={t("pz-api-reference:try.real_about")}
        />
      )}
      <div className="[&_input:not(:placeholder-shown)]:[-webkit-text-security:disc]">
        <InputField
          size="lg"
          orientation="vertical"
          // Not a field for a password: a browser offers to keep those. It must not check the spelling either, because
          // some send the text away for that.
          type="text"
          dir="ltr"
          autoComplete="off"
          autoCapitalize="off"
          autoCorrect="off"
          spellCheck={false}
          data-1p-ignore
          data-lpignore="true"
          label={t("pz-api-reference:try.token")}
          required
          placeholder="pz_…"
          hint={
            <Sentence
              id="pz-api-reference:try.token_about"
              values={{ server: new URL(serverHere()).host }}
              parts={{
                link: (
                  <Link
                    href="/settings/profile/api-tokens/"
                    target="_blank"
                    rel="noreferrer"
                    className="text-accent-primary underline underline-offset-2"
                  >
                    {t("pz-api-reference:try.make_token")}
                  </Link>
                ),
              }}
            />
          }
          error={problemOf("token")}
          value={token}
          onChange={(event) => onToken(event.target.value)}
        />
      </div>
      {parameters.map((parameter) => {
        const about = aboutOf(parameter, language);
        return (
          <ValueField
            key={parameter.name}
            name={parameter.name}
            schema={parameter.schema}
            isRequired={!!parameter.required}
            value={typed[parameter.name] ?? ""}
            onChange={(value) => onType(parameter.name, value)}
            hint={
              about ? <Markdown isInline>{about}</Markdown> : <FoundIn operation={operation} parameter={parameter} />
            }
            error={problemOf(`parameter ${parameter.name}`)}
          />
        );
      })}
      {isForm &&
        Object.entries(body.schema.properties ?? {}).map(([name, schema]) =>
          schema.format === "binary" ? (
            <FileField
              key={name}
              name={name}
              isRequired={!!body.schema.required?.includes(name)}
              file={files[name]}
              error={problemOf(`form ${name}`)}
              onChange={(file) => onFile(name, file)}
            />
          ) : (
            <ValueField
              key={name}
              name={name}
              schema={schema}
              isRequired={!!body.schema.required?.includes(name)}
              value={typed[name] ?? ""}
              onChange={(value) => onType(name, value)}
              error={problemOf(`form ${name}`)}
            />
          )
        )}
      {body && !isForm && (
        <div className="flex flex-col items-start gap-2">
          <div className="w-full [&_textarea]:font-code [&_textarea]:text-caption-md-regular [&_textarea]:leading-5">
            <TextAreaField
              size="lg"
              autoResize
              maxRows={24}
              dir="ltr"
              autoComplete="off"
              spellCheck={false}
              label={t("pz-api-reference:body.title")}
              required={body.isRequired}
              hint={t(body.isRequired ? "pz-api-reference:try.body" : "pz-api-reference:try.body_optional")}
              error={isJsonRight ? problemOf("body") : problems.body}
              value={text}
              onChange={(event) => onText(event.target.value)}
            />
          </div>
          {onReset && (
            <Button
              variant="ghost"
              size="sm"
              stretch="auto"
              label={t("pz-api-reference:try.reset")}
              onClick={onReset}
            />
          )}
        </div>
      )}
      <div>
        <Button
          type="submit"
          variant={isDeleting ? "danger" : "primary"}
          size="lg"
          stretch="auto"
          label={t(isDeleting ? "pz-api-reference:try.delete" : "pz-api-reference:try.send")}
          loading={isSending}
        />
      </div>
      <ConfirmDialog
        isOpen={isAsking}
        variant="danger"
        title={t("pz-api-reference:try.sure")}
        content={
          <>
            {t("pz-api-reference:try.sure_about")}{" "}
            <code dir="ltr" className="font-code [overflow-wrap:anywhere] [unicode-bidi:isolate]">
              {`${method} ${BASE}${pathOf(operation, typed)}`}
            </code>
          </>
        }
        isSubmitting={false}
        primaryButtonText={{ default: t("pz-api-reference:try.delete_now") }}
        handleClose={() => setIsAsking(false)}
        handleSubmit={() => {
          setIsAsking(false);
          onSend();
        }}
      />
    </form>
  );
}
