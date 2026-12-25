// Copyright (c) 2023-present Plane Software, Inc. and contributors
// SPDX-License-Identifier: AGPL-3.0-only
// See the LICENSE file for details.

import { useState } from "react";
import { observer } from "mobx-react";
import Link from "next/link";
import { TextButton } from "@makeplane/propel/components/text-button";
import { useTranslation } from "@plane/i18n";
import { useUser } from "@/hooks/store/user";
import { useProjectZero } from "@/projectzero/store/use-projectzero";
import type { TLatestRun } from "@/projectzero/services/assistant.service";

export const LatestRun = observer(function LatestRun() {
  const { assistant } = useProjectZero();
  const { data: user } = useUser();
  const run = assistant.latestFor(user?.id);
  if (!run || !user || !assistant.open) return null;
  return <RunOffer key={run.id} run={run} timezone={user.user_timezone ?? undefined} />;
});

function RunOffer({ run, timezone }: { run: TLatestRun; timezone?: string }) {
  const { assistant } = useProjectZero();
  const { t, currentLocale } = useTranslation();
  const [show, setShow] = useState(false);
  const time = new Intl.DateTimeFormat(currentLocale, {
    timeZone: timezone || undefined,
    numberingSystem: "latn",
    hour: "numeric",
    minute: "2-digit",
  }).format(new Date(run.at));
  return (
    <section data-latest-run className="mb-4 rounded-lg border border-subtle p-2.5 text-body-xs-regular text-secondary">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <span>{t("pz-assistant:recovery.offer", { time, count: run.results.length })}</span>
        <TextButton
          size="md"
          variant="primary"
          aria-expanded={show}
          label={t(show ? "pz-assistant:recovery.hide" : "pz-assistant:recovery.show")}
          onClick={() => {
            assistant.markShown(run);
            setShow(!show);
          }}
        />
      </div>
      {show && (
        <ol aria-label={t("pz-assistant:results")} className="mt-1 divide-y divide-subtle">
          {run.results.map((result) => (
            <li key={result.n} className="flex flex-wrap items-center justify-between gap-2 py-1.5">
              <span>{t("pz-assistant:recovery.done", { n: result.n })}</span>
              {result.thing && (
                <Link
                  href={result.thing.link}
                  onClick={() => matchMedia("(max-width: 767px)").matches && assistant.close()}
                  className="text-body-xs-medium text-link-primary hover:text-link-primary-hover"
                >
                  {result.thing.ref ? <bdi dir="ltr">{result.thing.ref}</bdi> : t("pz-assistant:open_page")}
                </Link>
              )}
            </li>
          ))}
        </ol>
      )}
    </section>
  );
}
