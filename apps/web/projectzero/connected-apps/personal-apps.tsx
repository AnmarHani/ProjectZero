// SPDX-License-Identifier: AGPL-3.0-only

import { observer } from "mobx-react";
import { PROFILE_SETTINGS } from "@plane/constants";
import { useTranslation } from "@plane/i18n";
import { ProfileSettingsHeading } from "@/components/settings/profile/heading";
import { useUser } from "@/hooks/store/user";
import { Calendly } from "@/projectzero/calendar/calendly";

const nothing = () => Promise.resolve();

/** A person's own accounts in other apps, in their own settings. */
export const PersonalApps = observer(function PersonalApps() {
  const { t } = useTranslation();
  const { data: user } = useUser();
  if (!user) return null;
  return (
    <div className="flex size-full flex-col gap-6">
      <ProfileSettingsHeading
        title={t(PROFILE_SETTINGS["connected-apps"].i18n_label)}
        description={t("pz-connected-apps:personal.about")}
      />
      <Calendly userId={user.id} zone={user.user_timezone || "UTC"} refresh={nothing} asCard />
    </div>
  );
});
