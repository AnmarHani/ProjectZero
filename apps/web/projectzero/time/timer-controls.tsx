/**
 * Copyright (c) 2023-present Plane Software, Inc. and contributors
 * SPDX-License-Identifier: AGPL-3.0-only
 * See the LICENSE file for details.
 */

import { useState } from "react";
import { Button } from "@makeplane/propel/components/button";
import { Icon } from "@makeplane/propel/components/icon";
import { PauseOutline, PlayOutline, StopOutline } from "@makeplane/propel/icons";
import { setToast } from "@plane/blocks/toast";
import { useTranslation } from "@plane/i18n";
import type { TPzError } from "@/projectzero/services/pz-api.service";
import { timeService } from "@/projectzero/services/time.service";
import type { TTimeEntry } from "@/projectzero/services/time.service";
import { durationKey } from "./duration";
import { refreshTime } from "./refresh";

type Action = "pause" | "resume" | "stop";

type Props = {
  entry: TTimeEntry;
  canPause: boolean;
  canStop: boolean;
};

/** Permission to stop a timer may remain after permission to open its work item is lost. */
export function TimerControls({ entry, canPause, canStop }: Props) {
  const { t } = useTranslation();
  const [busy, setBusy] = useState<Action | null>(null);
  const toggle = entry.running ? "pause" : "resume";
  const perform = async (action: Action) => {
    if (busy) return;
    setBusy(action);
    try {
      const result = await timeService[action](entry.id);
      if (action === "stop")
        setToast({ type: "success", title: t("pz-time:bar.stopped", { time: t(...durationKey(result.minutes)) }) });
    } catch (error) {
      setToast({ type: "error", title: (error as TPzError).message || t("pz-common:try_again") });
    } finally {
      await refreshTime();
      setBusy(null);
    }
  };

  return (
    <div className="flex flex-wrap items-center gap-1.5">
      {canPause && (
        <Button
          size="md"
          stretch="auto"
          variant="secondary"
          icon={<Icon icon={entry.running ? PauseOutline : PlayOutline} size="sm" />}
          label={t(`pz-time:bar.${toggle}`)}
          loading={busy === toggle}
          disabled={busy !== null}
          onClick={() => void perform(toggle)}
        />
      )}
      {canStop ? (
        <Button
          size="md"
          stretch="auto"
          variant="secondary"
          icon={<Icon icon={StopOutline} size="sm" />}
          label={t("pz-time:bar.stop")}
          loading={busy === "stop"}
          disabled={busy !== null}
          onClick={() => void perform("stop")}
        />
      ) : (
        <span className="text-body-xs-regular text-tertiary">{t("pz-time:bar.unavailable")}</span>
      )}
    </div>
  );
}
