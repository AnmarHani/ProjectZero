// SPDX-License-Identifier: AGPL-3.0-only

import { useState } from "react";
import { Button } from "@makeplane/propel/components/button";
import { useTranslation } from "@plane/i18n";
import { useReason } from "@/projectzero/components/reason-dialog";
import { resolveService } from "@/projectzero/services/resolve.service";
import { useRequestCommand } from "../detail/use-request";
import type { TRequestDetail } from "../types";

/** For its requester and the managers of the department. Nobody else has the button. Sharing asks for a reason. */
export function ShareWithAdmins({ request: { id, pz } }: { request: TRequestDetail }) {
  const { t } = useTranslation();
  const run = useRequestCommand();
  const { withReason, reasonDialog } = useReason();
  const [isBusy, setIsBusy] = useState(false);
  const command = (["share", "unshare"] as const).find((name) => pz.actions.includes(name));
  if (!command) return null;

  const press = async () => {
    setIsBusy(true);
    await run(() =>
      command === "share" ? withReason((reason) => resolveService.share(id, reason)) : resolveService.unshare(id)
    );
    setIsBusy(false);
  };
  return (
    <div>
      {reasonDialog}
      <Button
        variant="secondary"
        size="sm"
        stretch="auto"
        label={t(`pz-request-readers:${command}`)}
        loading={isBusy}
        onClick={() => void press()}
      />
    </div>
  );
}
