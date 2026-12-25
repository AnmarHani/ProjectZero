// SPDX-License-Identifier: AGPL-3.0-only

import { useState } from "react";
import { pick } from "lodash-es";
import { observer } from "mobx-react";
import useSWR from "swr";
import { Button } from "@makeplane/propel/components/button";
import { InputField } from "@makeplane/propel/components/input-field";
import { API_BASE_URL } from "@plane/constants";
import { useTranslation } from "@plane/i18n";
import { loadBrand } from "@plane/utils";
import { useUser } from "@/hooks/store/user";
import { CouldNotLoad } from "@/projectzero/components/could-not-load";
import { NoticeRules } from "@/projectzero/email/notice-rules";
import { RelayForm } from "@/projectzero/email/relay-form";
import { TestEmail } from "@/projectzero/email/test-email";
import { DRAWINGS } from "@/projectzero/pictures/drawings";
import { Picture } from "@/projectzero/pictures/picture";
import { brandingService } from "@/projectzero/services/branding.service";
import { emailSettingsService } from "@/projectzero/services/email-settings.service";
import type { TRelay } from "@/projectzero/services/email-settings.service";
import type { TPzError } from "@/projectzero/services/pz-api.service";
import { Choice } from "../guide/choice";
import { StepFrame } from "../guide/step-frame";
import type { TStepProps } from "../guide/step-frame";
import { StepLoader } from "../guide/step-loader";

const BRAND_TEXTS = [
  "product_name",
  "primary_color",
  "support_label",
  "support_target",
  "help_links",
  "home_shortcuts",
] as const;
const SERVERS = ["google", "microsoft", "other"] as const;
type TServer = (typeof SERVERS)[number];
/** The addresses under which these two take emails from a program. */
const KNOWN: Record<TServer, { name?: string; start: Partial<TRelay> }> = {
  google: { name: "Google", start: { host: "smtp.gmail.com", port: 587, security: "tls" } },
  microsoft: { name: "Microsoft 365", start: { host: "smtp.office365.com", port: 587, security: "tls" } },
  other: { start: { host: "" } },
};

/** The mail server with a test, which notices go by email, and where questions of people go. */
export const EmailStep = observer(function EmailStep({ nav }: TStepProps) {
  const { t } = useTranslation();
  const { data: user } = useUser();
  const relay = useSWR("pz-email-settings", emailSettingsService.load, { revalidateOnFocus: false });
  const brand = useSWR("pz-branding", brandingService.load, { revalidateOnFocus: false });
  const [server, setServer] = useState<TServer | null>(null);
  const [support, setSupport] = useState<string>();
  const [supportError, setSupportError] = useState("");
  const [showsNotices, setShowsNotices] = useState(false);

  if (relay.error || brand.error)
    return (
      <CouldNotLoad title={t("pz-setup:could_not_load")} retry={() => Promise.all([relay.mutate(), brand.mutate()])} />
    );
  if (!relay.data || !brand.data) return <StepLoader />;

  const { data } = relay;
  const isOpen = server !== null || data.enabled;
  const target = support ?? (brand.data.support_target || user?.email || "");

  const save = async () => {
    if (target === brand.data?.support_target || !brand.data) return true;
    try {
      const next = await brandingService.save({ ...pick(brand.data, BRAND_TEXTS), support_target: target }, {});
      await loadBrand(API_BASE_URL);
      await brand.mutate(next, { revalidate: false });
    } catch (error) {
      if (!Object.keys((error as TPzError).details?.fields ?? {}).includes("support_target")) throw error;
      setSupportError(t("pz-branding:needed.support_target"));
      return false;
    }
    return true;
  };

  return (
    <StepFrame
      nav={nav}
      hasForms
      title={t("pz-setup:steps.email.title")}
      about={t("pz-setup:steps.email.about")}
      onContinue={save}
      stage={<Picture label={t("pz-setup:steps.email.picture")}>{DRAWINGS.mail()}</Picture>}
    >
      <InputField
        size="lg"
        orientation="vertical"
        type="email"
        dir="ltr"
        maxLength={500}
        label={t("pz-setup:steps.email.support")}
        description={t("pz-setup:steps.email.support_about")}
        value={target}
        onChange={(event) => {
          setSupport(event.target.value.trim());
          setSupportError("");
        }}
        error={supportError || undefined}
      />
      {!data.enabled && (
        <div className="flex flex-col gap-2">
          <span id="setup-server" className="text-body-xs-medium text-secondary">
            {t("pz-setup:steps.email.which")}
          </span>
          <div role="radiogroup" aria-labelledby="setup-server" className="grid gap-2.5 sm:grid-cols-3">
            {SERVERS.map((one) => (
              <Choice
                key={one}
                kind="one"
                title={KNOWN[one].name ?? t("pz-setup:steps.email.other")}
                isChosen={server === one}
                onChoose={() => setServer(one)}
              />
            ))}
          </div>
        </div>
      )}
      {isOpen && (
        <div className="@container flex flex-col gap-8">
          <RelayForm
            key={`${server}-${data.enabled}-${data.host}`}
            saved={data}
            start={
              data.enabled || !server
                ? undefined
                : { ...KNOWN[server].start, username: user?.email ?? "", from_address: user?.email ?? "" }
            }
            onSave={async (values) => relay.mutate(await emailSettingsService.save(values), { revalidate: false })}
          />
          {data.enabled && (
            <TestEmail
              lastReport={data.last_test}
              onReport={(last_test) => void relay.mutate({ ...data, last_test }, { revalidate: false })}
            />
          )}
          {showsNotices ? (
            <NoticeRules />
          ) : (
            <div>
              <Button
                variant="secondary"
                size="md"
                stretch="auto"
                label={t("pz-setup:steps.email.notices")}
                onClick={() => setShowsNotices(true)}
              />
            </div>
          )}
        </div>
      )}
    </StepFrame>
  );
});
