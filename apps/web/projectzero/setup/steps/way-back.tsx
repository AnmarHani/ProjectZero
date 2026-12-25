// SPDX-License-Identifier: AGPL-3.0-only

import { useState } from "react";
import useSWR from "swr";
import { Banner } from "@makeplane/propel/components/banner";
import { Button } from "@makeplane/propel/components/button";
import { CheckboxField } from "@makeplane/propel/components/checkbox-field";
import { InputField } from "@makeplane/propel/components/input-field";
import { useTranslation } from "@plane/i18n";
import { CouldNotLoad } from "@/projectzero/components/could-not-load";
import { DRAWINGS } from "@/projectzero/pictures/drawings";
import { Picture } from "@/projectzero/pictures/picture";
import type { TPzError } from "@/projectzero/services/pz-api.service";
import { setupService } from "@/projectzero/services/setup.service";
import type { TWayBack } from "@/projectzero/services/setup.service";
import { StepFrame } from "../guide/step-frame";
import type { TStepProps } from "../guide/step-frame";
import { StepLoader } from "../guide/step-loader";
import { qrCode } from "@/projectzero/components/qr";

const secretOf = (address: string) => new URL(address).searchParams.get("secret") ?? "";
const inFours = (text: string) => text.replace(/(.{4})(?=.)/g, "$1 ");

/** The one account of the admin console, for the day nobody can sign in to the app. Its codes are shown this once. */
export function WayBackStep({ nav }: TStepProps) {
  const { t, currentLocale } = useTranslation();
  const {
    data: exists,
    error,
    mutate,
  } = useSWR("pz-setup-way-back", setupService.hasWayBack, {
    revalidateOnFocus: false,
  });
  const [email, setEmail] = useState("");
  const [refusal, setRefusal] = useState("");
  const [way, setWay] = useState<(TWayBack & { email: string }) | null>(null);
  const [isKept, setIsKept] = useState(false);

  if (error) return <CouldNotLoad title={t("pz-setup:could_not_load")} retry={mutate} />;
  if (exists === undefined) return <StepLoader />;

  const make = async () => {
    if (way || exists) return true;
    if (!/^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(email)) {
      setRefusal(t("pz-setup:first.needed.email"));
      return false;
    }
    try {
      setWay({ ...(await setupService.makeWayBack(email)), email });
    } catch (refused) {
      const { code, message } = refused as TPzError;
      if (code !== "has_account") throw refused;
      setRefusal(message);
    }
    return false;
  };

  const lines = way && [
    `${window.location.origin}/admin/`,
    `${t("pz-setup:steps.way_back.email")}: ${way.email}`,
    `${t("pz-setup:steps.way_back.password")}: ${way.password}`,
    `${t("pz-setup:steps.way_back.key")}: ${inFours(secretOf(way.address))}`,
    "",
    t("pz-setup:steps.way_back.codes"),
    ...way.codes,
  ];
  const title = t("pz-setup:steps.way_back.sheet");

  const keep = () => {
    const url = URL.createObjectURL(new Blob([[title, "", ...lines!].join("\n")], { type: "text/plain" }));
    const link = Object.assign(document.createElement("a"), { href: url, download: "way-back-in.txt" });
    link.click();
    URL.revokeObjectURL(url);
    setIsKept(true);
  };
  const print = () => {
    const frame = document.createElement("iframe");
    frame.hidden = true;
    document.body.append(frame);
    const page = frame.contentDocument!;
    page.documentElement.lang = currentLocale;
    page.documentElement.dir = currentLocale === "ar" ? "rtl" : "ltr";
    const heading = page.createElement("h1");
    heading.textContent = title;
    const text = page.createElement("pre");
    text.textContent = lines!.join("\n");
    text.style.cssText = "font: 15px/1.9 monospace; unicode-bidi: plaintext";
    page.body.append(heading, text);
    frame.contentWindow!.addEventListener("afterprint", () => frame.remove());
    frame.contentWindow!.print();
    setIsKept(true);
  };

  return (
    <StepFrame
      nav={nav}
      title={t("pz-setup:steps.way_back.title")}
      about={t(exists && !way ? "pz-setup:steps.way_back.there" : "pz-setup:steps.way_back.about")}
      onContinue={make}
      isReady={!way || isKept}
      continueLabel={!way && !exists ? t("pz-setup:steps.way_back.make") : undefined}
      stage={
        way ? (
          <Sheet way={way} title={title} />
        ) : (
          <Picture label={t("pz-setup:steps.way_back.picture")}>{DRAWINGS.key()}</Picture>
        )
      }
    >
      {way ? (
        <>
          <Banner variant="warning" placement="inline" title={t("pz-setup:steps.way_back.once")} />
          <div className="flex flex-wrap gap-2">
            <Button
              variant="secondary"
              size="lg"
              stretch="auto"
              label={t("pz-setup:steps.way_back.print")}
              onClick={print}
            />
            <Button
              variant="secondary"
              size="lg"
              stretch="auto"
              label={t("pz-setup:steps.way_back.save")}
              onClick={keep}
            />
          </div>
          <CheckboxField
            size="md"
            label={t("pz-setup:steps.way_back.kept")}
            checked={isKept}
            onCheckedChange={setIsKept}
          />
        </>
      ) : (
        !exists && (
          <InputField
            size="xl"
            orientation="vertical"
            type="email"
            dir="ltr"
            autoComplete="off"
            maxLength={255}
            label={t("pz-setup:steps.way_back.email")}
            description={t("pz-setup:steps.way_back.email_about")}
            placeholder="emergency@example.com"
            value={email}
            onChange={(event) => {
              setEmail(event.target.value.trim());
              setRefusal("");
            }}
            error={refusal || undefined}
          />
        )
      )}
    </StepFrame>
  );
}

/** What is printed or saved, as it looks. */
function Sheet({ way, title }: { way: TWayBack & { email: string }; title: string }) {
  const { t } = useTranslation();
  const rows = qrCode(way.address);
  const facts = [
    [t("pz-setup:steps.way_back.console"), `${window.location.host}/admin/`],
    [t("pz-setup:steps.way_back.email"), way.email],
    [t("pz-setup:steps.way_back.password"), way.password],
    [t("pz-setup:steps.way_back.key"), inFours(secretOf(way.address))],
  ];
  return (
    <div className="flex flex-col gap-5 rounded-lg bg-surface-1 p-6 text-primary shadow-raised-200">
      <h3 className="text-h5-semibold">{title}</h3>
      <div className="flex flex-col items-start gap-5 sm:flex-row">
        {rows && (
          <div className="flex w-36 shrink-0 flex-col gap-2">
            {/* A reader needs dark on white and a margin, also in the dark theme. */}
            <svg
              viewBox={`-3 -3 ${rows.length + 6} ${rows.length + 6}`}
              role="img"
              aria-label={t("pz-setup:steps.way_back.qr")}
              className="w-full rounded-md bg-white"
              shapeRendering="crispEdges"
            >
              <path
                fill="#000"
                d={rows.flatMap((row, y) => row.flatMap((isDark, x) => (isDark ? `M${x} ${y}h1v1h-1z` : []))).join("")}
              />
            </svg>
            <p className="text-caption-md-regular text-tertiary">{t("pz-setup:steps.way_back.scan")}</p>
          </div>
        )}
        <dl className="flex min-w-0 flex-1 flex-col gap-3">
          {facts.map(([name, value]) => (
            <div key={name}>
              <dt className="text-caption-md-regular text-tertiary">{name}</dt>
              <dd className="font-code text-body-xs-medium break-all" dir="ltr">
                <span className="block text-start">{value}</span>
              </dd>
            </div>
          ))}
        </dl>
      </div>
      <div className="flex flex-col gap-2">
        <p className="text-caption-md-regular text-tertiary">{t("pz-setup:steps.way_back.codes")}</p>
        <ul className="grid grid-cols-1 gap-x-5 gap-y-1.5 font-code text-body-xs-regular sm:grid-cols-2" dir="ltr">
          {way.codes.map((code) => (
            <li key={code} className="truncate">
              {code}
            </li>
          ))}
        </ul>
      </div>
    </div>
  );
}
