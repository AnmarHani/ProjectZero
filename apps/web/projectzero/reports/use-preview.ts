// SPDX-License-Identifier: AGPL-3.0-only

import { useCallback, useEffect, useRef, useState } from "react";
import type { TPzError } from "@/projectzero/services/pz-api.service";
import { reportsService } from "@/projectzero/services/reports.service";
import type { TReportOptions } from "@/projectzero/services/reports.service";
import { problemOf } from "./options";

/** Long enough that a sentence being typed is not drawn letter by letter. */
const PAUSE = 800;
/** The page keeps the old file until the new one stands there. */
const KEPT = 10_000;

/** The report as it would be, drawn again after each change. The last one stays while the next is on its way. */
export function usePreview(projectId: string, options: TReportOptions | null, isShown: boolean) {
  const [url, setUrl] = useState<string>();
  const [isBusy, setIsBusy] = useState(false);
  const [failure, setFailure] = useState<TPzError>();
  const [round, setRound] = useState(0);
  const last = useRef<string | undefined>(undefined);
  const wanted = options && !problemOf(options) ? JSON.stringify(options) : "";

  useEffect(() => {
    if (!wanted || !isShown) return;
    const controller = new AbortController();
    const load = async () => {
      setIsBusy(true);
      setFailure(undefined);
      try {
        const file = await reportsService.preview(projectId, JSON.parse(wanted) as TReportOptions, controller.signal);
        if (controller.signal.aborted) return;
        const before = last.current;
        last.current = URL.createObjectURL(file);
        setUrl(last.current);
        if (before) setTimeout(() => URL.revokeObjectURL(before), KEPT);
      } catch (refusal) {
        if (controller.signal.aborted) return;
        setFailure(refusal as TPzError);
      }
      setIsBusy(false);
    };
    const timer = setTimeout(() => void load(), last.current ? PAUSE : 0);
    return () => {
      clearTimeout(timer);
      controller.abort();
    };
  }, [projectId, wanted, isShown, round]);

  useEffect(() => () => (last.current ? URL.revokeObjectURL(last.current) : undefined), []);

  return { url, isBusy, failure, retry: useCallback(() => setRound((before) => before + 1), []) };
}
