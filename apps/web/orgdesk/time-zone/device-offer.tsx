// SPDX-License-Identifier: AGPL-3.0-only

import { observer } from "mobx-react";
import { Button } from "@makeplane/propel/components/button";
import { useTranslation } from "@plane/i18n";
import { useUser } from "@/hooks/store/user";

const deviceTimeZone = (): string | undefined => {
  try {
    return Intl.DateTimeFormat().resolvedOptions().timeZone || undefined;
  } catch {
    return undefined;
  }
};

/**
 * New people get the organization's time zone (TK-405). When the device says another one, this offers it under the
 * time zone of the profile, and the person confirms it with one press. Nothing changes by itself.
 */
type Props = { onUse: (zone: string) => void };

export const OrgdeskDeviceTimeZone = observer(function OrgdeskDeviceTimeZone({ onUse }: Props) {
  const { t } = useTranslation();
  const { data: user } = useUser();
  const device = deviceTimeZone();
  if (!user || !device || device === user.user_timezone) return null;
  return (
    <div className="flex items-center justify-between gap-4 py-2">
      <span className="text-body-xs-regular text-tertiary">{t("od-time-zone:device", { zone: device })}</span>
      <Button
        variant="secondary"
        size="sm"
        stretch="auto"
        label={t("od-time-zone:use_device")}
        onClick={() => onUse(device)}
      />
    </div>
  );
});
