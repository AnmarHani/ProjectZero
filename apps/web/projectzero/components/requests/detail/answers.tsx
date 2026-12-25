// SPDX-License-Identifier: AGPL-3.0-only

import { observer } from "mobx-react";
import { LockOutline } from "@makeplane/propel/icons";
import { useTranslation } from "@plane/i18n";
import { renderFormattedDate } from "@plane/utils";
import { useUser } from "@/hooks/store/user";
import { problemOf } from "@/projectzero/components/forms/validate";
import { FileRow } from "@/projectzero/fields/file-row";
import { displayValue, isEmptyValue } from "@/projectzero/fields/format";
import { isFileType } from "@/projectzero/fields/types";
import { requestFileHref } from "@/projectzero/services/request-file.service";
import type { TRequestAnswer, TRequestDetail } from "../types";

/** Numbers, amounts and times are written in the way of the reader. */
const WRITTEN = new Set<TRequestAnswer["type"]>(["number", "money", "datetime", "rating"]);
/** What a press on an answer opens. */
const ADDRESSES: Partial<Record<TRequestAnswer["type"], string>> = { link: "", email: "mailto:", phone: "tel:" };

const Answer = observer(function Answer({ item, requestId }: { item: TRequestAnswer; requestId: string }) {
  const { t, currentLocale } = useTranslation();
  const { data: currentUser } = useUser();
  const { type, display, value, config = {}, files = [] } = item;
  if (files.length > 0)
    return (
      <ul className="flex flex-col gap-1">
        {files.map((file) => (
          <FileRow key={file.id} file={file} href={requestFileHref(requestId, file.id)} />
        ))}
      </ul>
    );
  // The ID of a file that is not there any more says nothing.
  if (isEmptyValue(value) || !display || isFileType(type))
    return <span className="text-placeholder">{t("pz-forms:no_answer")}</span>;
  const address = ADDRESSES[type];
  if (address !== undefined && !problemOf({ type, required: true }, value))
    return (
      <a
        href={`${address}${type === "phone" ? display.replace(/[^+\d]/g, "") : display}`}
        target={type === "link" ? "_blank" : undefined}
        rel="noopener noreferrer"
        className="break-all text-link-primary hover:text-link-primary-hover"
      >
        <bdi>{display}</bdi>
      </a>
    );
  const written = WRITTEN.has(type)
    ? displayValue({ type, config, options: [] }, value, currentLocale, currentUser?.user_timezone ?? "UTC")
    : type === "date" && renderFormattedDate(display);
  return (
    <p dir="auto" className="break-words whitespace-pre-wrap">
      {written || display}
    </p>
  );
});

/** The questions of the form with what was answered, in the sections of the form. */
export function RequestAnswers({ request }: { request: TRequestDetail }) {
  const { t } = useTranslation();
  return (
    <div className="flex flex-col gap-6">
      {request.pz.answers.map(({ section, items }) => (
        <section key={items[0]?.key ?? section} aria-label={section || undefined} className="flex flex-col gap-4">
          {section && (
            <h3 className="text-body-sm-semibold text-primary">
              <bdi>{section}</bdi>
            </h3>
          )}
          <dl className="flex flex-col gap-4">
            {items.map((item) => (
              <div key={item.key} className="flex flex-col gap-1">
                <dt className="text-body-xs-regular text-tertiary">
                  <bdi>{item.label}</bdi>
                </dt>
                <dd className="text-body-sm-regular text-primary">
                  <Answer item={item} requestId={request.id} />
                </dd>
              </div>
            ))}
          </dl>
        </section>
      ))}
      {request.pz.status.standard === "waiting_for_approval" && (
        <p className="flex items-start gap-1.5 text-caption-md-regular text-tertiary">
          <LockOutline className="mt-0.5 size-3.5 shrink-0" aria-hidden="true" />
          {t("pz-approvals:locked")}
        </p>
      )}
    </div>
  );
}
