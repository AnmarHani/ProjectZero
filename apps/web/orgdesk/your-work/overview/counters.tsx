// SPDX-License-Identifier: AGPL-3.0-only

import type { ReactNode } from "react";
import { observer } from "mobx-react";
import Link from "next/link";
import { Loader } from "@plane/blocks/skeleton";
import { useTranslation } from "@plane/i18n";
import { cn } from "@plane/utils";
import { useRequestPages } from "@/orgdesk/components/requests/list/use-request-pages";
import { useUser } from "@/hooks/store/user";
import { wallClock } from "@/orgdesk/fields/time";
import { sinceText } from "@/orgdesk/i18n/dates";
import { approvalService } from "@/orgdesk/services/approval.service";
import { resolveService } from "@/orgdesk/services/resolve.service";
import { useDay } from "../use-day";
import { useWorkTabs } from "../use-work-tabs";
import type { TOverviewProps } from "./overview";
import { useToday } from "./use-today";

type TCounter = { count: number; label: string; href: string; children?: ReactNode };

/** A number that leads to what it counts, on a card like the counts of Plane's profile page. */
const Counter = ({ count, label, href, children }: TCounter) => (
  <Link
    href={href}
    className="flex min-w-0 items-center gap-4 rounded-xl border border-subtle-1 bg-layer-2 px-5 py-3 outline-none hover:border-strong focus-visible:ring-2 focus-visible:ring-accent-strong"
  >
    <span className={cn("text-h3-semibold tabular-nums", count ? "text-primary" : "text-tertiary")}>{count}</span>
    <span className="flex min-w-0 flex-col">
      <span className="text-body-xs-medium text-primary">{label}</span>
      <span className="text-caption-md-regular text-tertiary empty:hidden">{children}</span>
    </span>
  </Link>
);

/** Since when the decision waits that has waited longest, if that was not today. The tab "Approvals" starts with the
 * same rows. */
const WaitingSince = observer(function WaitingSince({ count }: { count: number }) {
  const { t, currentLocale } = useTranslation();
  const { data: currentUser } = useUser();
  const today = useDay();
  const { rows } = useRequestPages("waiting", approvalService.waiting);
  const oldest = rows?.[0]?.od.assignment.waiting_since;
  if (!oldest) return null;
  const since = wallClock(new Date(oldest), currentUser?.user_timezone ?? "UTC")[0];
  return (
    since < today && t("od-your-work:counters.waiting", { count, day: sinceText(`${since}T12:00`, currentLocale) })
  );
});

/** How many requests nobody has taken. The tab "To resolve" has the same rows. */
function NotTaken() {
  const { t } = useTranslation();
  const { rows, hasMore } = useRequestPages("to-resolve", resolveService.list);
  const count = hasMore ? 0 : rows?.filter(({ od }) => od.group === "unassigned").length;
  return !!count && t("od-your-work:counters.not_taken", { count });
}

/** What waits for the person today. A counter that can never apply to them is not there. */
export const Counters = observer(function Counters({ root }: TOverviewProps) {
  const { t } = useTranslation();
  const { tabs, isLoading } = useWorkTabs();
  const today = useToday();
  if (isLoading || today === undefined)
    return (
      <Loader>
        <Loader.Item height="66px" />
      </Loader>
    );

  const countOf = (key: "approvals" | "to-resolve") => tabs.find((tab) => tab.key === key)?.count;
  const approvals = countOf("approvals");
  const toResolve = countOf("to-resolve");
  // "0 tasks" alone would only say again what the list of personal tasks says.
  const isAlone = typeof approvals !== "number" && typeof toResolve !== "number";
  if (isAlone && !today?.due && !today?.overdue) return null;

  return (
    <section aria-label={t("od-your-work:counters.title")} className="@container">
      <div className="grid gap-3 empty:hidden @[40rem]:auto-cols-fr @[40rem]:grid-flow-col">
        {typeof approvals === "number" && (
          <Counter
            count={approvals}
            label={t("od-your-work:counters.approvals", { count: approvals })}
            href={`${root}/approvals/`}
          >
            {approvals > 0 && <WaitingSince count={approvals} />}
          </Counter>
        )}
        {typeof toResolve === "number" && (
          <Counter
            count={toResolve}
            label={t("od-your-work:counters.to_resolve", { count: toResolve })}
            href={`${root}/to-resolve/`}
          >
            {toResolve > 0 && <NotTaken />}
          </Counter>
        )}
        {today && (
          <Counter
            count={today.due}
            label={t("od-your-work:counters.due", { count: today.due })}
            href={today.due > 0 && today.due === today.personal ? `${root}/personal-tasks/` : `${root}/assigned/`}
          >
            {today.overdue > 0 ? (
              <span className="text-danger-primary">
                {t("od-your-work:counters.overdue", { count: today.overdue })}
              </span>
            ) : (
              today.personal > 0 &&
              today.personal < today.due &&
              t("od-your-work:counters.personal", { count: today.personal })
            )}
          </Counter>
        )}
      </div>
    </section>
  );
});
