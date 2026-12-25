// SPDX-License-Identifier: AGPL-3.0-only

import { useId } from "react";
import type { ReactNode } from "react";
import { Switch } from "@makeplane/propel/components/switch";
import { SettingsBoxedControlItem } from "@/components/settings/boxed-control-item";

type Props = {
  icon: ReactNode;
  name: string;
  about: string;
  isOn: boolean;
  isSaving: boolean;
  /** Why it cannot be switched now. */
  whyFixed: string | undefined;
  onSwitch: (isOn: boolean) => void;
  children?: ReactNode;
};

/** One way to sign in, drawn like Plane's features: its switch at the top, and below what it needs. */
export function MethodCard({ icon, name, about, isOn, isSaving, whyFixed, onSwitch, children }: Props) {
  const reason = useId();
  return (
    <SettingsBoxedControlItem
      icon={icon}
      title={name}
      description={about}
      control={
        <div className="flex items-center gap-3">
          {whyFixed && (
            <span id={reason} className="max-w-64 text-caption-md-regular text-tertiary md:text-end">
              {whyFixed}
            </span>
          )}
          <Switch
            size="md"
            aria-label={name}
            aria-describedby={whyFixed && reason}
            checked={isOn}
            disabled={isSaving || !!whyFixed}
            onCheckedChange={onSwitch}
          />
        </div>
      }
      footer={children || undefined}
    />
  );
}
