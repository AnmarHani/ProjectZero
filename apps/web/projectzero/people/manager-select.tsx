// SPDX-License-Identifier: AGPL-3.0-only

import { useTranslation } from "@plane/i18n";
import { ProjectZeroAudiencePicker } from "@/projectzero/components/audience-picker";
import type { TPersonRef } from "@/projectzero/services/people.service";

type Props = {
  label: string;
  value: TPersonRef | null;
  onChange: (person: TPersonRef | null) => void;
  hint?: string;
  error?: string;
  disabled?: boolean;
};

/** One person. Choosing another takes the place of the first. */
export function ProjectZeroPersonPicker({ value, onChange, ...field }: Props) {
  return (
    <ProjectZeroAudiencePicker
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

export function ProjectZeroManagerSelect(props: Omit<Props, "label">) {
  const { t } = useTranslation();
  return <ProjectZeroPersonPicker label={t("pz-people:manager")} {...props} />;
}
