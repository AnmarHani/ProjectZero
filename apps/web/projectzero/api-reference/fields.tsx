// SPDX-License-Identifier: AGPL-3.0-only

import { useId, useState } from "react";
import type { ReactNode } from "react";
import Link from "next/link";
import { ChevronRightOutline } from "@makeplane/propel/icons";
import { useTranslation } from "@plane/i18n";
import { cn } from "@plane/utils";
import { Markdown } from "./markdown";
import { aboutOf, listFor } from "./model";
import { useReference } from "./reference";
import { fieldsOf, kindOf } from "./schema";
import type { TField } from "./schema";
import type { TOperation, TParameter, TSchema } from "./types";

const Code = ({ children }: { children: ReactNode }) => (
  <code dir="ltr" className="font-code [overflow-wrap:anywhere] [unicode-bidi:isolate]">
    {children}
  </code>
);

/** What the values have to keep to, in words. */
function useLimits() {
  const { t } = useTranslation();
  return ({ enum: options, maxLength, minimum, maximum, default: usual }: TSchema) => {
    const said = [
      maxLength && t("pz-api-reference:field.longest", { count: maxLength }),
      minimum !== undefined && maximum !== undefined
        ? t("pz-api-reference:field.between", { low: minimum, high: maximum })
        : minimum !== undefined
          ? t("pz-api-reference:field.least", { low: minimum })
          : maximum !== undefined && t("pz-api-reference:field.most", { high: maximum }),
    ].filter(Boolean);
    const hasUsual = usual !== undefined && usual !== null && usual !== "" && typeof usual !== "object";
    return { options, said: said.join(" "), usual: hasUsual ? String(usual) : undefined };
  };
}

type RowProps = {
  name: string;
  field: Pick<TField, "value" | "isList" | "canBeNull" | "hasFields">;
  /** What is unusual about it, such as that it has to be there. */
  note?: string;
  isRequired?: boolean;
  children?: ReactNode;
  answers?: boolean;
};

function FieldRow({ name, field, note, isRequired, children, answers }: RowProps) {
  const { t } = useTranslation();
  const limitsOf = useLimits();
  const id = useId();
  const [isOpen, setIsOpen] = useState(false);
  const { value, isList, canBeNull, hasFields } = field;
  const { options, said, usual } = limitsOf(value);
  const kind = t(`pz-api-reference:kind.${isList ? "many" : "one"}.${kindOf(value)}`);
  return (
    <li className="flex flex-col gap-1 py-2.5 text-body-xs-regular text-secondary">
      <p className="flex flex-wrap items-baseline gap-x-2.5 gap-y-0.5">
        <span className="text-body-xs-medium text-primary">
          <Code>{name}</Code>
        </span>
        <span className="text-tertiary">{canBeNull ? t("pz-api-reference:kind.or_null", { kind }) : kind}</span>
        {note && (
          <span className={cn("text-caption-md-medium", isRequired ? "text-danger-primary" : "text-tertiary")}>
            {note}
          </span>
        )}
      </p>
      {children}
      {options && (
        <p className="flex flex-wrap gap-1.5">
          {options.map((option) => (
            <span key={option} className="rounded-sm bg-layer-1 px-1.5 py-px text-caption-md-regular text-primary">
              <Code>{option}</Code>
            </span>
          ))}
        </p>
      )}
      {(said || usual) && (
        <p>
          {said}
          {said && usual && " "}
          {usual && (
            <>
              {t("pz-api-reference:field.usual")} <Code>{usual}</Code>
            </>
          )}
        </p>
      )}
      {hasFields && (
        <>
          <button
            type="button"
            aria-expanded={isOpen}
            aria-controls={`${id}in`}
            aria-label={t("pz-api-reference:field.inside_of", { name })}
            className="flex w-fit cursor-pointer items-center gap-1 rounded-sm text-body-xs-medium text-accent-primary outline-none hover:underline focus-visible:ring-2 focus-visible:ring-accent-strong"
            onClick={() => setIsOpen(!isOpen)}
          >
            <span
              className={cn("transition-transform motion-reduce:transition-none", isOpen && "rotate-90 rtl:-rotate-90")}
            >
              <ChevronRightOutline className="pz-mirror-inline size-3.5" aria-hidden focusable={false} />
            </span>
            {t(isList ? "pz-api-reference:field.each" : "pz-api-reference:field.inside")}
          </button>
          <div id={`${id}in`} className="ms-1.5 border-s border-subtle ps-4 empty:hidden">
            {isOpen && <Fields schema={value} answers={answers} />}
          </div>
        </>
      )}
    </li>
  );
}

/** What stands in an object. In an answer, what can be missing is the exception, in a body what must not. */
export function Fields({ schema, answers }: { schema: TSchema; answers?: boolean }) {
  const { t } = useTranslation();
  const { reference } = useReference();
  return (
    <ul className="flex flex-col divide-y divide-subtle">
      {fieldsOf(schema, reference.shapes).map((field) => (
        <FieldRow
          key={field.name}
          name={field.name}
          field={field}
          isRequired={!answers && field.isRequired}
          answers={answers}
          note={
            answers
              ? field.isRequired
                ? undefined
                : t("pz-api-reference:field.sometimes")
              : field.isRequired
                ? t("pz-api-reference:field.required")
                : undefined
          }
        />
      ))}
    </ul>
  );
}

const asField = (schema: TSchema) => ({ value: schema, isList: false, canBeNull: false, hasFields: false });

/** Where the value of a part of the path comes from. */
export function FoundIn({ operation, parameter }: { operation: TOperation; parameter: TParameter }) {
  const { t } = useTranslation();
  const { reference, hrefOf } = useReference();
  const list = parameter.in === "path" && listFor(reference.operations, operation.path, parameter.name);
  if (!list) return null;
  return (
    <span>
      {t("pz-api-reference:field.from")}{" "}
      <Link href={hrefOf(list.id)} className="text-accent-primary hover:underline">
        <Code>{`${list.method} ${list.path}`}</Code>
      </Link>
    </span>
  );
}

export function Parameters({ operation }: { operation: TOperation }) {
  const { t } = useTranslation();
  const { language } = useReference();
  return (
    <ul className="flex flex-col divide-y divide-subtle">
      {operation.parameters.map((parameter) => {
        const about = aboutOf(parameter, language);
        return (
          <FieldRow
            key={parameter.name}
            name={parameter.name}
            field={asField(parameter.schema)}
            isRequired={parameter.required}
            note={
              parameter.required
                ? t("pz-api-reference:field.required")
                : parameter.in === "header"
                  ? t("pz-api-reference:field.header")
                  : undefined
            }
          >
            {about && (
              <p>
                <Markdown isInline>{about}</Markdown>
              </p>
            )}
            <FoundIn operation={operation} parameter={parameter} />
          </FieldRow>
        );
      })}
    </ul>
  );
}
