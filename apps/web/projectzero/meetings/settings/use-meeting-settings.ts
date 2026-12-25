// SPDX-License-Identifier: AGPL-3.0-only

import useSWR from "swr";
import { useUser } from "@/hooks/store/user";
import { meetingSettingsService } from "@/projectzero/services/meetings-settings.service";

export const useMeetingSettings = () => {
  const { data: user } = useUser();
  return useSWR(user ? ["pz-meeting-settings", user.id] : null, meetingSettingsService.load);
};
