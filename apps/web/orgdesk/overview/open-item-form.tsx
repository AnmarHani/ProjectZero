// SPDX-License-Identifier: AGPL-3.0-only

import { useState } from "react";
import { Button } from "@makeplane/propel/components/button";
import { InputField } from "@makeplane/propel/components/input-field";
import { useTranslation } from "@plane/i18n";
import { openEmergencyDialog } from "@/orgdesk/emergency/emergency-dialog";

/** Starts from a number that the person already knows. There is no list to choose from, because titles are content. */
export function OpenItemForm() {
  const { t } = useTranslation();
  const [typed, setTyped] = useState("");
  const number = typed.trim().toUpperCase();
  return (
    <form
      className="flex flex-wrap items-end gap-3"
      onSubmit={(event) => {
        event.preventDefault();
        if (number) openEmergencyDialog(number);
      }}
    >
      <div className="w-72">
        <InputField
          size="md"
          orientation="vertical"
          label={t("od-overview:open_one")}
          placeholder="WEB-17"
          value={typed}
          onChange={(event) => setTyped(event.target.value)}
        />
      </div>
      <Button
        type="submit"
        variant="secondary"
        size="md"
        stretch="auto"
        label={t("common.continue")}
        disabled={!number}
      />
    </form>
  );
}
