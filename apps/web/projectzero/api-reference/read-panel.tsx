// SPDX-License-Identifier: AGPL-3.0-only

import type { ReactNode } from "react";
import { useTranslation } from "@plane/i18n";
import { Fields, Parameters } from "./fields";
import { isJson, refusalsOf } from "./model";
import { useReference } from "./reference";
import { fieldsOf, kindOf, resolved, rowOf } from "./schema";
import type { TOperation, TSchema } from "./types";

function Section({ title, aside, children }: { title: string; aside?: ReactNode; children: ReactNode }) {
  return (
    <section className="flex flex-col gap-1">
      <h2 className="flex flex-wrap items-baseline gap-x-2.5 text-body-md-semibold text-primary">
        {title}
        {aside && <span className="text-body-xs-regular text-tertiary">{aside}</span>}
      </h2>
      <div className="text-body-xs-regular text-secondary">{children}</div>
    </section>
  );
}

const STATUSES = new Set(["200", "201", "202", "204", "302"]);

function Shape({ schema }: { schema: TSchema }) {
  const { t } = useTranslation();
  const { reference } = useReference();
  const { shapes } = reference;
  const row = rowOf(schema, shapes);
  const { schema: own } = resolved(schema, shapes);
  const isList = own.type === "array";
  const shown = row ?? (isList ? own.items : own) ?? {};
  if (!row && fieldsOf(shown, shapes).length === 0)
    return <p>{t(`pz-api-reference:kind.${isList ? "many" : "one"}.${kindOf(resolved(shown, shapes).schema)}`)}</p>;
  return (
    <>
      {(row || isList) && <p>{t(row ? "pz-api-reference:answer.page" : "pz-api-reference:answer.list")}</p>}
      <Fields schema={shown} answers />
    </>
  );
}

/** What there is to know before calling it. */
export function ReadPanel({ operation }: { operation: TOperation }) {
  const { t } = useTranslation();
  const { parameters, body, answers } = operation;
  return (
    <div className="flex flex-col gap-8">
      {parameters.length > 0 && (
        <Section title={t("pz-api-reference:parameters")}>
          <Parameters operation={operation} />
        </Section>
      )}
      {body && (
        <Section
          title={t("pz-api-reference:body.title")}
          aside={
            !isJson(body.type)
              ? t("pz-api-reference:body.form")
              : body.isRequired
                ? undefined
                : t("pz-api-reference:body.optional")
          }
        >
          <Fields schema={body.schema} />
        </Section>
      )}
      {answers.map(({ status, type, schema }) => (
        <Section
          key={status}
          title={t("pz-api-reference:answer.title")}
          aside={
            <>
              <bdi>{status}</bdi> {STATUSES.has(status) && t(`pz-api-reference:answer.${status}`)}
            </>
          }
        >
          {schema ? (
            <Shape schema={schema} />
          ) : (
            type && status !== "302" && <p>{t("pz-api-reference:answer.file", { type })}</p>
          )}
        </Section>
      ))}
      <Section title={t("pz-api-reference:refusal.title")}>
        <p>{t("pz-api-reference:refusal.about")}</p>
        <dl className="mt-1 flex flex-col divide-y divide-subtle">
          {refusalsOf(operation).map((reason) => (
            <div key={reason} className="flex gap-4 py-2">
              <dt dir="ltr" className="w-18 shrink-0 font-code text-body-xs-medium text-primary rtl:text-end">
                {STATUS_OF[reason]}
              </dt>
              <dd className="min-w-0">{t(`pz-api-reference:refusal.${reason}`)}</dd>
            </div>
          ))}
        </dl>
      </Section>
    </div>
  );
}

const STATUS_OF: Record<string, string> = {
  wrong: "400, 422",
  area_not_given: "403",
  closed_to_limited: "403",
  not_found: "404",
  conflict: "409",
  too_large: "413",
  token: "401",
  too_many: "429",
};
