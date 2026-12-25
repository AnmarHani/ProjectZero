// Copyright (c) 2023-present Plane Software, Inc. and contributors
// SPDX-License-Identifier: AGPL-3.0-only
// See the LICENSE file for details.

import { InputField } from "@makeplane/propel/components/input-field";
import { useTranslation } from "@plane/i18n";
import { ProjectZeroFormRenderer } from "@/projectzero/components/forms/form-renderer";
import { ProjectZeroAfterYouSend } from "@/projectzero/components/requests/new-request/after-you-send";
import { ProjectZeroWhoCanRead } from "@/projectzero/components/requests/readers/who-can-read";
import { isolated, label } from "@/projectzero/i18n/label";
import type { TRow } from "./confirm";
import { requestFields } from "./request-review";

type Props = { row: TRow; locked: boolean; onChange: (name: string, value: unknown) => void };

export function RequestDraft({ row, locked, onChange }: Props) {
  const { t, currentLocale } = useTranslation();
  const { type, form, steps, title, answers, errors } = requestFields(row);
  for (const mark of row.action.marks) {
    if (answers[mark.field] == null && !errors[mark.field]) errors[mark.field] = mark.code;
  }
  if (!type || !form) return <p role="alert">{t("pz-new-request:no_such_type")}</p>;
  return (
    <div className="flex min-w-0 flex-col gap-4">
      <p dir="auto" className="text-body-sm-medium wrap-anywhere text-primary">
        {label(type.name, currentLocale)}
      </p>
      <InputField
        size="lg"
        orientation="vertical"
        type="text"
        dir="auto"
        data-request-title
        value={title}
        maxLength={255}
        disabled={locked}
        onChange={(event) => onChange("title", event.target.value)}
        label={t("pz-assistant:request.title")}
        error={!title.trim() ? t("pz-assistant:request.title_needed") : undefined}
      />
      <ProjectZeroFormRenderer
        form={form}
        values={answers}
        errors={errors}
        onChange={(id, value) => onChange("answers", { ...answers, [id]: value })}
        disabled={locked}
      />
      <section className="flex flex-col gap-1.5">
        <h3 className="text-body-xs-medium text-primary">{t("pz-new-request:after.title")}</h3>
        <ProjectZeroAfterYouSend steps={steps} department={label(type.department.name, currentLocale)} />
      </section>
      <section className="flex flex-col gap-1.5">
        <h3 className="text-body-xs-medium text-primary">{t("pz-new-request:readers.title")}</h3>
        <ProjectZeroWhoCanRead readers={type.readers} isSent={false} />
      </section>
    </div>
  );
}

export function SendRequest({ row, draft }: { row: TRow; draft: TRow | undefined }) {
  const { t, currentLocale } = useTranslation();
  const type = draft?.action.request_type;
  if (!type) return <p role="alert">{t("pz-new-request:no_such_type")}</p>;
  if (draft.result?.state === "done" && !row.result && !row.checked)
    return <p role="status">{t("pz-assistant:request.stays")}</p>;
  const steps = requestFields(draft).steps.filter(({ isSkipped }) => !isSkipped);
  const first = steps[0];
  const count = row.action.missing_answers?.length ?? 0;
  const who =
    first && new Intl.ListFormat(currentLocale).format(first.approvers.map(({ label: name }) => isolated(name)));
  return (
    <div className="flex flex-col gap-1.5 text-body-sm-regular text-secondary">
      <p>
        {first
          ? t("pz-assistant:request.approval", {
              count: steps.length,
              who: who || isolated(label(first.name, currentLocale)),
            })
          : t("pz-assistant:request.queue", { department: isolated(label(type.department.name, currentLocale)) })}
      </p>
      <p role="status">
        {count ? t("pz-assistant:request.missing", { count }) : t("pz-assistant:request.consequence")}
      </p>
    </div>
  );
}
