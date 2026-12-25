// Copyright (c) 2023-present Plane Software, Inc. and contributors
// SPDX-License-Identifier: AGPL-3.0-only
// See the LICENSE file for details.

import useSWR from "swr";
import { Button } from "@makeplane/propel/components/button";
import { useTranslation } from "@plane/i18n";
import useDebounce from "@/hooks/use-debounce";
import { useUser } from "@/hooks/store/user";
import { templateService, type TScheduleAsk } from "@/projectzero/services/template.service";
import type { TPzError } from "@/projectzero/services/pz-api.service";
import { TemplatePlan } from "../plan-outline";

export function useFirstOccurrence(body: TScheduleAsk | null) {
  const { data: user } = useUser();
  const { currentLocale } = useTranslation();
  const request = body && JSON.stringify(body);
  const asked = useDebounce(request, 350);
  const active = user && request && request === asked;
  const { data, error, isValidating, mutate } = useSWR(
    active ? ["pz-first-occurrence", user.id, currentLocale, request] : null,
    () => templateService.previewSchedule(body!),
    { keepPreviousData: false, shouldRetryOnError: false }
  );
  const plan = active && !error ? data?.plan : null;
  return {
    plan,
    error: active ? (error as TPzError | undefined) : undefined,
    loading: !active || isValidating,
    retry: mutate,
  };
}

export function FirstOccurrence({
  preview,
  projectId,
  waiting,
}: {
  preview: ReturnType<typeof useFirstOccurrence>;
  projectId: string;
  waiting: boolean;
}) {
  const { t } = useTranslation();
  const { plan, error, retry } = preview;
  return (
    <section className="flex flex-col gap-2 border-t border-subtle pt-3">
      <h3 className="text-body-sm-medium text-primary">{t("pz-templates:repeat.first")}</h3>
      {waiting && <p className="text-body-xs-regular text-secondary">{t("pz-templates:repeat.example")}</p>}
      {error?.code === "invalid_schedule" ? (
        // What is missing or wrong is said at each field.
        <p role="status" className="text-body-sm-regular text-secondary">
          {t("pz-templates:repeat.first_waits")}
        </p>
      ) : error ? (
        <p role="alert" className="text-body-sm-regular text-danger-primary">
          {error.message || t("pz-templates:use.could_not_plan")}{" "}
          <Button variant="secondary" size="xs" stretch="auto" label={t("common.retry")} onClick={() => void retry()} />
        </p>
      ) : !plan ? (
        <p role="status" className="text-body-sm-regular text-secondary">
          {t("pz-templates:use.planning")}
        </p>
      ) : (
        <>
          <TemplatePlan plan={plan} projectId={projectId} />
          {plan.problems
            .filter(({ at }) => at === "start" || at.startsWith("var:"))
            .map((problem) => (
              <p key={problem.at + problem.code} role="alert" className="text-body-xs-regular text-danger-primary">
                {problem.message}
              </p>
            ))}
          {[...new Set(plan.left_out.map(({ why }) => why))].map((why) => (
            <p key={why} className="text-body-xs-regular text-secondary">
              {why}
            </p>
          ))}
        </>
      )}
    </section>
  );
}
