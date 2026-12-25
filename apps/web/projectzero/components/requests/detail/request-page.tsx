// SPDX-License-Identifier: AGPL-3.0-only

import { useRef } from "react";
import type { ReactNode } from "react";
import { observer } from "mobx-react";
import { Loader } from "@plane/blocks/skeleton";
import { useTranslation } from "@plane/i18n";
import { PageHead } from "@/components/core/page-title";
import useSize from "@/hooks/use-window-size";
import { CouldNotLoad } from "@/projectzero/components/could-not-load";
import { ProjectZeroRequestBar } from "./actions";
import { RequestBanners } from "./request-banners";
import { ProjectZeroRequestView } from "./request-view";
import { useRequestAt } from "./use-request-at";

type Props = {
  workItem: string;
  /** Plane's page. It starts only when there is no request to show. */
  children: ReactNode;
};

/** A request at its own address, in the frame of Plane's page of a work item. */
export const ProjectZeroRequestPage = observer(function ProjectZeroRequestPage({ workItem, children }: Props) {
  const { t } = useTranslation();
  const isWide = useSize()[0] >= 768;
  const { isPlane, request, error, retry } = useRequestAt(workItem);
  const main = useRef<HTMLDivElement>(null);

  if (isPlane) return children;
  if (!request && error) return <CouldNotLoad title={t("pz-requests:could_not_load_one")} retry={retry} />;
  // The skeleton of Plane's page, so that nothing jumps when Plane answers.
  if (!request)
    return (
      <Loader className="flex h-full gap-5 p-5">
        <div className="basis-2/3 space-y-2">
          <Loader.Item height="30px" width="40%" />
          <Loader.Item height="15px" width="60%" />
          <Loader.Item height="15px" width="60%" />
          <Loader.Item height="15px" width="40%" />
        </div>
        <div className="basis-1/3 space-y-3">
          <Loader.Item height="30px" />
          <Loader.Item height="30px" />
          <Loader.Item height="30px" />
          <Loader.Item height="30px" />
        </div>
      </Loader>
    );
  return (
    <div className="flex size-full flex-col overflow-hidden">
      <PageHead title={`${request.pz.number} ${request.name}`} />
      <RequestBanners request={request} />
      <div className="flex min-h-0 flex-1">
        <div className="flex min-w-0 flex-1 flex-col">
          <div
            ref={main}
            role="group"
            aria-label={request.name}
            tabIndex={-1}
            className="assistant-room vertical-scrollbar scrollbar-md min-h-0 flex-1 overflow-y-auto px-8 py-6 outline-none"
          >
            <ProjectZeroRequestView request={request} column={isWide ? "main" : undefined} />
          </div>
          <ProjectZeroRequestBar key={request.id} request={request} onDone={() => main.current?.focus()} />
        </div>
        {isWide && (
          <div className="assistant-room vertical-scrollbar scrollbar-md h-full w-80 shrink-0 overflow-y-auto border-s border-subtle px-6 py-6">
            <ProjectZeroRequestView request={request} column="aside" />
          </div>
        )}
      </div>
    </div>
  );
});
