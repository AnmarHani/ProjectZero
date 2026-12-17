// SPDX-License-Identifier: AGPL-3.0-only

import { LockOutline } from "@makeplane/propel/icons";
import { useTranslation } from "@plane/i18n";
import { renderFormattedDate } from "@plane/utils";
import type { TRequestAnswer, TRequestDetail } from "../types";

const textOf = ({ type, display }: TRequestAnswer) => (type === "date" && renderFormattedDate(display)) || display;

/** The questions of the form with what was answered, in the sections of the form. */
export function RequestAnswers({ request }: { request: TRequestDetail }) {
  const { t } = useTranslation();
  return (
    <div className="flex flex-col gap-6">
      {request.od.answers.map(({ section, items }) => (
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
                  {item.display ? (
                    <p dir="auto" className="break-words whitespace-pre-wrap">
                      {textOf(item)}
                    </p>
                  ) : (
                    <span className="text-placeholder">{t("od-forms:no_answer")}</span>
                  )}
                </dd>
              </div>
            ))}
          </dl>
        </section>
      ))}
      {request.od.status.standard === "waiting_for_approval" && (
        <p className="flex items-start gap-1.5 text-caption-md-regular text-tertiary">
          <LockOutline className="mt-0.5 size-3.5 shrink-0" aria-hidden="true" />
          {t("od-approvals:locked")}
        </p>
      )}
    </div>
  );
}
