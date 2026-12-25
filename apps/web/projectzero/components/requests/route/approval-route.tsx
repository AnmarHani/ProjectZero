// SPDX-License-Identifier: AGPL-3.0-only

import { cn } from "@plane/utils";
import { Stop } from "./stop";
import type { TStop } from "./stops";

/** More stops than this get too narrow for their names. */
const MOST_ACROSS = 7;

type Props = {
  stops: TStop[];
  /** `across` is for wide places. Where there are less than 640 px, it runs downward as well. */
  direction: "across" | "down";
};

/** The way of a request from the person who sends it, through every approval, to the end. */
export function ProjectZeroApprovalRoute({ stops, direction }: Props) {
  const isAcross = direction === "across" && stops.length <= MOST_ACROSS;
  return (
    <div className="@container">
      <ol className={cn("flex flex-col", isAcross && "@[640px]:flex-row")}>
        {stops.map((stop, at) => (
          // The stops of a request never change places.
          // eslint-disable-next-line react/no-array-index-key
          <Stop key={at} stop={stop} isLast={at === stops.length - 1} isAcross={isAcross} />
        ))}
      </ol>
    </div>
  );
}
