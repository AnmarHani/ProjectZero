// SPDX-License-Identifier: AGPL-3.0-only

import { useSearchParams } from "react-router";

/** The workload stands beside the layouts of a project's work items, with its own address and nothing saved. */
export function useWorkloadTab() {
  const [params, setParams] = useSearchParams();
  const show = (isOn: boolean) =>
    setParams(
      (now) => {
        const next = new URLSearchParams(now);
        if (isOn) next.set("show", "workload");
        else next.delete("show");
        return next;
      },
      { replace: true }
    );
  return { isOn: params.get("show") === "workload", open: () => show(true), close: () => show(false) };
}
export type TWorkloadTab = ReturnType<typeof useWorkloadTab>;
