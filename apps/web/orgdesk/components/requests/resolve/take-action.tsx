// SPDX-License-Identifier: AGPL-3.0-only

import { useState } from "react";
import { Button } from "@makeplane/propel/components/button";
import { useTranslation } from "@plane/i18n";
import { resolveService } from "@/orgdesk/services/resolve.service";
import { useRowCommand } from "../list/use-row-command";

/** In the row of a request that nobody has. */
export function TakeButton({ id, number }: { id: string; number: string }) {
  const { t } = useTranslation();
  const command = useRowCommand(number);
  const [isRunning, setIsRunning] = useState(false);

  const take = async () => {
    setIsRunning(true);
    await command(() => resolveService.take(id));
    setIsRunning(false);
  };

  return (
    <Button
      size="sm"
      variant="secondary"
      stretch="auto"
      label={t("od-to-resolve:take")}
      aria-label={t("od-to-resolve:take_one", { number })}
      loading={isRunning}
      onClick={() => void take()}
    />
  );
}
