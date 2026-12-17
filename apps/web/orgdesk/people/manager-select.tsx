// SPDX-License-Identifier: AGPL-3.0-only

import { useTranslation } from "@plane/i18n";
import { OrgdeskAudiencePicker } from "@/orgdesk/components/audience-picker";
import type { TPersonRef } from "@/orgdesk/services/people.service";

type Props = {
  value: TPersonRef | null;
  onChange: (manager: TPersonRef | null) => void;
  hint?: string;
  error?: string;
  disabled?: boolean;
};

/** One person. Choosing another takes the place of the first. */
export function OrgdeskManagerSelect({ value, onChange, ...field }: Props) {
  const { t } = useTranslation();
  return (
    <OrgdeskAudiencePicker
      label={t("od-people:manager")}
      kinds={["person"]}
      value={value ? [{ kind: "person", id: value.id, label: value.display_name }] : []}
      onChange={(people) => {
        const last = people.at(-1);
        onChange(last?.id ? { id: last.id, display_name: last.label } : null);
      }}
      {...field}
    />
  );
}
