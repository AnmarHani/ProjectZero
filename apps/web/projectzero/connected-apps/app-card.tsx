// SPDX-License-Identifier: AGPL-3.0-only

import type { ReactNode } from "react";
import { Button } from "@makeplane/propel/components/button";
import { Icon } from "@makeplane/propel/components/icon";
import type { IconGlyph } from "@makeplane/propel/components/icon";
import { TickCircleFilled, WarningTriangleFilled } from "@makeplane/propel/icons";
import { Loader } from "@plane/blocks/skeleton";
import { useTranslation } from "@plane/i18n";
import { SettingsBoxedControlItem } from "@/components/settings/boxed-control-item";

type Props = {
  /** The app's own name, the same in every language. */
  name: string;
  icon: IconGlyph;
  about: string;
  /** Undefined while it is loading. */
  state: "connected" | "attention" | "off" | undefined;
  /** The account behind a connection. */
  account?: string;
  /** Set when the state could not be loaded. */
  retry?: () => unknown;
  /** The one thing to do next. */
  control: ReactNode;
};

/** An app outside: what it does here, how its connection stands and one button. */
export function AppCard({ name, icon, about, state, account, retry, control }: Props) {
  const { t } = useTranslation();
  const standing = () => {
    if (retry) return t("pz-connected-apps:could_not_load");
    if (!state) return <Loader.Item height="16px" width="120px" />;
    if (state === "off") return t("pz-connected-apps:off");
    const isFine = state === "connected";
    return (
      <span className="flex min-w-0 items-center gap-1.5 text-secondary">
        {isFine ? (
          <TickCircleFilled className="size-4 shrink-0 text-success-primary" aria-hidden="true" />
        ) : (
          <WarningTriangleFilled className="size-4 shrink-0 text-warning-primary" aria-hidden="true" />
        )}
        <span className="min-w-0 break-words">
          {isFine
            ? account
              ? t("pz-connected-apps:connected", { name: `\u2068${account}\u2069` })
              : t("pz-connected-apps:connected_plain")
            : t("pz-connected-apps:attention")}
        </span>
      </span>
    );
  };
  return (
    <SettingsBoxedControlItem
      icon={<Icon icon={icon} size="lg" tint="secondary" />}
      title={name}
      description={
        <span className="flex flex-col gap-1.5">
          <span>{about}</span>
          <span role={retry ? "alert" : undefined}>{standing()}</span>
        </span>
      }
      control={
        retry ? (
          <Button variant="secondary" size="md" stretch="auto" label={t("common.retry")} onClick={() => void retry()} />
        ) : (
          state && control
        )
      }
    />
  );
}
