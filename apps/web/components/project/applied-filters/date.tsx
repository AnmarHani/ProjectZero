/**
 * Copyright (c) 2023-present Plane Software, Inc. and contributors
 * SPDX-License-Identifier: AGPL-3.0-only
 * See the LICENSE file for details.
 */

import { observer } from "mobx-react";
import { PROJECT_CREATED_AT_FILTER_OPTIONS } from "@plane/constants";
// helpers
import { useTranslation } from "@plane/i18n"; // ORGDESK-PATCH(W20)
import { renderFormattedDate } from "@plane/utils"; // ORGDESK-PATCH(W20)
import { RemovableChip } from "@/components/common/removable-chip";
import { translateLiteral } from "@/orgdesk/i18n/literal"; // ORGDESK-PATCH(W20)
// constants

type Props = {
  editable: boolean | undefined;
  handleRemove: (val: string) => void;
  values: string[];
};

export const AppliedDateFilters = observer(function AppliedDateFilters(props: Props) {
  const { editable, handleRemove, values } = props;
  const { t } = useTranslation(); // ORGDESK-PATCH(W20)

  const getDateLabel = (value: string): string => {
    let dateLabel = "";

    const dateDetails = PROJECT_CREATED_AT_FILTER_OPTIONS.find((d) => d.value === value);

    if (dateDetails)
      dateLabel = translateLiteral(dateDetails.name); // ORGDESK-PATCH(W20)
    else {
      const dateParts = value.split(";");

      if (dateParts.length === 2) {
        const [date, time] = dateParts;

        dateLabel = t(`od-screens:filters.${time}`, { date: renderFormattedDate(date) ?? "" }); // ORGDESK-PATCH(W20)
      }
    }

    return dateLabel;
  };

  return (
    <>
      {values.map((date) => {
        const dateLabel = getDateLabel(date);

        return (
          <RemovableChip
            key={date}
            variant="soft"
            label={dateLabel}
            ariaLabel={dateLabel}
            onRemove={editable ? () => handleRemove(date) : undefined}
          />
        );
      })}
    </>
  );
});
