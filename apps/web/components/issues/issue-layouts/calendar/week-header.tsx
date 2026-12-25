/**
 * Copyright (c) 2023-present Plane Software, Inc. and contributors
 * SPDX-License-Identifier: AGPL-3.0-only
 * See the LICENSE file for details.
 */

import { observer } from "mobx-react";
import { getOrderedDays } from "@plane/utils";
import { useTranslation } from "@plane/i18n"; // PROJECTZERO-PATCH(W38)
import { DAYS_LIST } from "@plane/constants";
// helpers
// hooks
import { useUserProfile } from "@/hooks/store/user";
import { dayColumns, useShownDays } from "@/projectzero/work-surfaces/use-shown-days"; // PROJECTZERO-PATCH(W45)

type Props = {
  isLoading: boolean;
  showWeekends: boolean;
};

export const CalendarWeekHeader = observer(function CalendarWeekHeader(props: Props) {
  const { isLoading, showWeekends } = props;
  // hooks
  const { data } = useUserProfile();
  const startOfWeek = data?.start_of_the_week;

  // derived
  const { currentLocale } = useTranslation(); // PROJECTZERO-PATCH(W38)
  // PROJECTZERO-PATCH(W45) begin
  const isShown = useShownDays(showWeekends);
  const orderedDays = getOrderedDays(Object.values(DAYS_LIST), (item) => item.value, startOfWeek).filter((day) =>
    isShown(day.value)
  );
  // PROJECTZERO-PATCH(W45) end

  return (
    <div
      className="relative sticky top-0 z-[1] grid divide-subtle-1 text-body-xs-medium md:divide-x-[0.5px]"
      style={dayColumns(orderedDays.length)} // PROJECTZERO-PATCH(W45)
    >
      {isLoading && (
        <div className="absolute h-[1.5px] w-3/4 animate-[bar-loader_2s_linear_infinite] bg-accent-primary" />
      )}
      {orderedDays.map((day) => {
        return (
          <div
            key={day.shortTitle}
            className="flex h-11 items-center justify-center bg-layer-1 px-1 md:justify-end md:px-4"
          >
            {/* PROJECTZERO-PATCH(W38): January 4, 1970 was a Sunday. */}
            {new Date(1970, 0, 4 + day.value).toLocaleDateString(currentLocale, { weekday: "short" })}
          </div>
        );
      })}
    </div>
  );
});
