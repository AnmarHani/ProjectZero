// SPDX-License-Identifier: AGPL-3.0-only

import type { ReactNode } from "react";
import { useState } from "react";
import { observer } from "mobx-react";
import useSWR from "swr";
import { Banner } from "@makeplane/propel/components/banner";
import { Button } from "@makeplane/propel/components/button";
import { Loader } from "@plane/blocks/skeleton";
import { useTranslation } from "@plane/i18n";
import { renderFormattedPayloadDate } from "@plane/utils";
import { PageHead } from "@/components/core/page-title";
import { useUser } from "@/hooks/store/user";
import { useAppRouter } from "@/hooks/use-app-router";
import { BrandFrame } from "@/projectzero/brand/brand-frame";
import { dateText } from "@/projectzero/i18n/dates";
import { isolated } from "@/projectzero/i18n/label";
import { connectService } from "@/projectzero/services/connect.service";
import type { TAsking } from "@/projectzero/services/connect.service";
import type { TPzError } from "@/projectzero/services/pz-api.service";
import { AreasField } from "@/projectzero/tokens/areas-field";
import { EndField } from "@/projectzero/tokens/end-field";
import type { TEnd } from "@/projectzero/tokens/end-field";
import { allAreas, endOf } from "@/projectzero/tokens/model";
import { PlacesField } from "@/projectzero/tokens/places-field";
import type { TArea, TAreas, TTokenPlace } from "@/projectzero/tokens/types";
import { useRefusal } from "@/projectzero/tokens/use-refusal";
import { useAreas, useTokenRules } from "@/projectzero/tokens/use-tokens";
import { givenText } from "./given";
import { useSettled } from "./settled";

const ONCE = { revalidateOnFocus: false, revalidateOnReconnect: false, shouldRetryOnError: false };
const USUAL_DAYS = 30;
/** Trying again can help with these, and with nothing else that the server says. */
const PASSING = new Set(["network", "unknown", "too_many", "connect_unreadable"]);

/** The page on which a person lets an AI agent work with their account, or does not. */
export const Connect = observer(function Connect({ question }: { question: string }) {
  const { t } = useTranslation();
  const { data: user } = useUser();
  const areas = useAreas();
  const rules = useTokenRules();
  const asking = useSWR<TAsking, TPzError>(
    user ? ["pz-connect", user.id, question] : null,
    () => connectService.ask(question),
    ONCE
  );
  const error = asking.error ?? areas.error ?? rules.error;

  let content = <Waiting />;
  if (error) {
    const again = () => {
      void asking.mutate();
      void areas.mutate();
      void rules.mutate();
    };
    content = <NotPossible error={error} again={PASSING.has(error.code) ? again : undefined} />;
  } else if (asking.data && areas.data && rules.data)
    content = (
      <Question
        question={question}
        asking={asking.data}
        offered={areas.data}
        longest={rules.data.longest_days}
        signedIn={t("pz-connect:signed_in", {
          name: isolated(user?.display_name ?? ""),
          email: isolated(user?.email ?? ""),
        })}
      />
    );
  return (
    <BrandFrame className="max-w-lg pb-0">
      <PageHead title={t("pz-connect:title")} />
      {content}
    </BrandFrame>
  );
});

function Waiting() {
  return (
    <Loader className="flex flex-col gap-4">
      <Loader.Item height="32px" width="80%" />
      <Loader.Item height="60px" />
      <Loader.Item height="240px" />
    </Loader>
  );
}

/** `back` is there when the address of the program was checked. Nobody is sent anywhere without a click. */
function NotPossible({ error, again }: { error: TPzError; again?: () => void }) {
  const { t } = useTranslation();
  const router = useAppRouter();
  const { name, back } = error.details as { name?: string; back?: string };
  return (
    <>
      <div className="flex flex-col gap-2" role="alert">
        <h1 className="text-h4-medium text-primary">{t("pz-connect:not_possible")}</h1>
        <p className="text-body-sm-regular break-words text-secondary">
          {error.message || t("pz-connect:could_not_load")}
        </p>
      </div>
      <div className="flex flex-wrap gap-3">
        {again && <Button variant="primary" size="lg" stretch="auto" label={t("common.retry")} onClick={again} />}
        {back && name ? (
          <Button
            variant="secondary"
            size="lg"
            stretch="auto"
            label={t("pz-connect:back", { name: isolated(name) })}
            onClick={() => window.location.assign(back)}
          />
        ) : (
          <Button
            variant="secondary"
            size="lg"
            stretch="auto"
            label={t("pz-teams:join.home")}
            onClick={() => router.push("/")}
          />
        )}
      </div>
    </>
  );
}

type QuestionProps = {
  question: string;
  asking: TAsking;
  offered: TArea[];
  /** The longest lifetime in days that the organization allows, or null for any. */
  longest: number | null;
  signedIn: string;
};

function Question({ question, asking, offered, longest, signedIn }: QuestionProps) {
  const { t, currentLocale } = useTranslation();
  const messageOf = useRefusal();
  const [areas, setAreas] = useState<TAreas>(() => allAreas(offered, "read"));
  const [places, setPlaces] = useState<TTokenPlace[] | null>(null);
  const [end, setEnd] = useState<TEnd>({ choice: `${Math.min(longest ?? USUAL_DAYS, USUAL_DAYS)}`, day: "" });
  const [wasTried, setWasTried] = useState(false);
  const [isSending, setIsSending] = useState(false);
  const [error, setError] = useState<string>();

  const isSettled = useSettled();

  const host = isolated(asking.host);
  const isLocal = asking.doubt === "local";
  const until = endOf(end.choice, end.day);
  const lastDay = until ? renderFormattedPayloadDate(new Date(until)) : null;
  const problems = {
    areas: Object.keys(areas).length === 0 && t("pz-tokens:form.areas_needed"),
    places: places?.length === 0 && t("pz-tokens:form.places_needed"),
    end: end.choice === "day" && !end.day && t("pz-tokens:form.day_needed"),
  };
  const isIncomplete = Object.values(problems).some(Boolean);
  const problemOf = (field: keyof typeof problems) => (wasTried && problems[field]) || undefined;

  const allow = async () => {
    setWasTried(true);
    setError(undefined);
    if (isIncomplete) return;
    setIsSending(true);
    try {
      const allowed = { areas, places, expires_at: until ?? null };
      window.location.assign(await connectService.allow(question, allowed));
    } catch (refusal) {
      setError(messageOf(refusal));
      setIsSending(false);
    }
  };

  return (
    <>
      <div className="flex flex-col gap-2">
        <h1 className="text-h4-medium break-words text-primary">
          {isLocal ? t("pz-connect:wants_local") : t("pz-connect:wants", { host })}
        </h1>
        <p className="text-body-sm-regular break-words text-secondary">
          {t(isLocal ? "pz-connect:calls_itself_local" : "pz-connect:calls_itself", { name: isolated(asking.name) })}
          {asking.home &&
            asking.home !== asking.host &&
            ` ${t("pz-connect:described_by", { home: isolated(asking.home) })}`}
        </p>
        <p className="text-caption-md-regular break-words text-tertiary">{signedIn}</p>
      </div>
      {asking.doubt && (
        <Banner
          variant="warning"
          placement="inline"
          title={t(`pz-connect:doubt.${asking.doubt}`)}
          description={t(`pz-connect:doubt.${asking.doubt}_about`, { host })}
        />
      )}
      <AreasField
        offered={offered}
        value={areas}
        onChange={setAreas}
        label={t("pz-connect:areas")}
        about={t("pz-connect:areas_about")}
        error={problemOf("areas")}
      />
      <PlacesField value={places} onChange={setPlaces} error={problemOf("places")} />
      <EndField value={end} onChange={setEnd} longest={longest} error={problemOf("end")} />
      <p className="text-caption-md-regular text-tertiary">{t("pz-connect:later")}</p>
      <Decision
        given={
          isIncomplete
            ? t("pz-connect:given.open")
            : givenText({ areas, places, until: lastDay && dateText(lastDay, currentLocale) }, offered, t)
        }
        error={error ?? (wasTried && isIncomplete ? t("pz-tokens:form.incomplete") : undefined)}
      >
        <Button
          variant="primary"
          size="lg"
          stretch="auto"
          label={t("pz-connect:allow")}
          disabled={!isSettled}
          loading={isSending}
          onClick={() => void allow()}
        />
        <Button
          variant="secondary"
          size="lg"
          stretch="auto"
          label={t("cancel")}
          disabled={isSending}
          onClick={() => window.location.assign(asking.back)}
        />
      </Decision>
    </>
  );
}

/** Stays in sight while the choices above scroll, so that nobody allows more than they read here. */
function Decision({ given, error, children }: { given: string; error?: string; children: ReactNode }) {
  return (
    <div className="sticky bottom-0 z-10 -mx-1 flex flex-col gap-3 border-t border-subtle bg-surface-1 px-1 py-4">
      <p role="status" className="text-body-sm-medium text-balance break-words text-primary">
        {given}
      </p>
      {error && (
        <p role="alert" className="text-body-xs-regular text-danger-primary">
          {error}
        </p>
      )}
      <div className="flex gap-3">{children}</div>
    </div>
  );
}
