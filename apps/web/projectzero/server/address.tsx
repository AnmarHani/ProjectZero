// SPDX-License-Identifier: AGPL-3.0-only

import { Badge } from "@makeplane/propel/components/badge";
import { Banner } from "@makeplane/propel/components/banner";
import { useTranslation } from "@plane/i18n";
import { SettingsControlItem } from "@/components/settings/control-item";
import { SettingsHeading } from "@/components/settings/heading";
import { dateAndTime } from "@/projectzero/i18n/dates";
import type { TServer } from "@/projectzero/services/server.service";
import { Command } from "./command";

const DAY = 24 * 60 * 60 * 1000;
/** A certificate that renews itself is renewed about thirty days before its end, so this is late. */
const SOON = 14 * DAY;

/** The address and its certificate. They are set on the server, because a wrong one here would lock everybody out. */
export function Address({ https }: { https: TServer["https"] }) {
  const { t } = useTranslation();
  const { way, domain, is_on, certificate } = https;
  const left = certificate ? new Date(certificate.expires_at).getTime() - Date.now() : null;

  return (
    <section className="flex flex-col gap-4">
      <SettingsHeading variant="h6" title={t("pz-server:address.title")} description={t("pz-server:address.about")} />
      {left !== null && left < SOON && (
        <Banner
          variant={left < 0 ? "danger" : "warning"}
          placement="inline"
          title={t(left < 0 ? "pz-server:address.expired" : "pz-server:address.expires_soon")}
          description={t(`pz-server:address.renew_${way}`)}
        />
      )}
      <div className="flex flex-col">
        <SettingsControlItem
          title={t("pz-server:address.domain")}
          description={t("pz-server:address.domain_about")}
          control={
            <bdi dir="ltr" className="text-body-xs-regular break-all text-secondary">
              {domain}
            </bdi>
          }
        />
        <SettingsControlItem
          title="HTTPS"
          description={t(is_on ? `pz-server:address.way_${way}` : "pz-server:address.off_about")}
          control={
            <Badge
              variant={is_on ? "success" : "warning"}
              size="sm"
              label={t(is_on ? "pz-server:address.on" : "pz-server:address.off")}
            />
          }
        />
        {is_on && (
          <SettingsControlItem
            title={t("pz-server:address.certificate")}
            description={
              certificate
                ? t("pz-server:address.issuer", { issuer: certificate.issuer })
                : t("pz-server:address.not_readable")
            }
            control={
              certificate && (
                <span className="text-body-xs-regular text-secondary">
                  {t("pz-server:address.until", { when: dateAndTime(certificate.expires_at) })}
                </span>
              )
            }
          />
        )}
      </div>
      <div className="flex max-w-full flex-col items-start gap-2">
        <p className="text-body-xs-regular text-secondary">{t("pz-server:address.change")}</p>
        <Command text="./projectzero domain" />
      </div>
    </section>
  );
}
