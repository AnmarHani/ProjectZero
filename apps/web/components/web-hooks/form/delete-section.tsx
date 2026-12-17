/**
 * Copyright (c) 2023-present Plane Software, Inc. and contributors
 * SPDX-License-Identifier: AGPL-3.0-only
 * See the LICENSE file for details.
 */

import { useState } from "react";
import { Button } from "@makeplane/propel/components/button";
import { useTranslation } from "@plane/i18n"; // ORGDESK-PATCH(W20)
import { Collapsible } from "@makeplane/propel/components/collapsible";

type Props = {
  openDeleteModal: () => void;
};

export function WebhookDeleteSection(props: Props) {
  const { openDeleteModal } = props;
  const { t } = useTranslation(); // ORGDESK-PATCH(W20)
  // states
  const [isOpen, setIsOpen] = useState(false);

  return (
    <div className="w-full border-t border-subtle">
      <Collapsible
        open={isOpen}
        onOpenChange={setIsOpen}
        trigger={<span className="text-body-md-regular tracking-tight">{t("od-screens:webhooks.danger")}</span>} // ORGDESK-PATCH(W20)
      >
        <div className="flex flex-col gap-8">
          <span className="text-body-xs-regular tracking-tight">
            {/* ORGDESK-PATCH(W20) */}
            {t("od-screens:webhooks.danger_about")}
          </span>
          <div>
            <Button
              variant="danger"
              size="md"
              stretch="auto"
              label={t("od-screens:webhooks.delete")} // ORGDESK-PATCH(W20)
              onClick={openDeleteModal}
            />
          </div>
        </div>
      </Collapsible>
    </div>
  );
}
