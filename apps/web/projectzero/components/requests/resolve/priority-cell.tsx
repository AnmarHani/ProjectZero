// SPDX-License-Identifier: AGPL-3.0-only

import { PrioritySelect } from "@/components/dropdowns/priority/priority-select";
import { resolveService } from "@/projectzero/services/resolve.service";
import type { TRequestDetail } from "../types";
import { useChosen } from "./use-chosen";

export function PriorityCell({ request: { id, priority } }: { request: TRequestDetail }) {
  const [value, choose] = useChosen(priority ?? "none", (next) => resolveService.setPriority(id, next));
  return (
    <PrioritySelect
      value={value}
      onChange={(next) => void choose(next)}
      variant="select-ghost-md"
      className="h-8"
      tooltip
    />
  );
}
