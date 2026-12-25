// Copyright (c) 2023-present Plane Software, Inc. and contributors
// SPDX-License-Identifier: AGPL-3.0-only
// See the LICENSE file for details.

import { useEffect, useState } from "react";
import useSWR from "swr";
import { Button } from "@makeplane/propel/components/button";
import { InputField } from "@makeplane/propel/components/input-field";
import { CalendarOutline } from "@makeplane/propel/icons";
import { useTranslation } from "@plane/i18n";
import { CouldNotLoad } from "@/projectzero/components/could-not-load";
import { AppCard } from "@/projectzero/connected-apps/app-card";
import { calendlyFailure, calendlyProblem } from "@/projectzero/meetings/settings/problems";
import { momentText } from "@/projectzero/meetings/times";
import { calendarService, type Connection } from "./calendar.service";
import { CalendarDialog, useAction } from "./dialogs";

type Props = {
  userId: string;
  zone: string;
  refresh: () => Promise<unknown>;
  /** In the person's settings the button stands in a card that also says how the connection is. */
  asCard?: boolean;
};

/** A person's own Calendly: a button, and the window it opens. */
export function Calendly({ userId, zone, refresh, asCard }: Props) {
  const { t, currentLocale } = useTranslation();
  const [open, setOpen] = useState(false);
  const [disconnect, setDisconnect] = useState(false);
  const [token, setToken] = useState("");
  const [stalled, setStalled] = useState(false);
  const { busy, error, run, setError } = useAction();
  const status = useSWR(["pz-personal-calendly", userId], calendarService.status, {
    refreshInterval: (data) => (data?.state === "pending" && !stalled ? 3000 : 60000),
    onSuccess: (data) => {
      if (data.state === "ok") void refresh();
    },
  });
  const data = status.data;
  const pending = data?.state === "pending";
  useEffect(() => {
    if (!pending) return;
    const timer = setTimeout(() => setStalled(true), 90000);
    return () => {
      clearTimeout(timer);
      setStalled(false);
    };
  }, [pending]);
  const change = (request: () => Promise<Connection>) =>
    void run(async () => {
      let result: Connection;
      try {
        result = await request();
      } catch (problem) {
        setError(t(calendlyFailure(problem, true)));
        return;
      }
      await status.mutate(result, false);
      setToken("");
      setDisconnect(false);
      if (!result.connected) setOpen(false);
      if (result.state === "ok") await refresh();
    });
  const close = () => {
    setOpen(false);
    setToken("");
    setDisconnect(false);
    setError("");
  };
  const label = data?.connected
    ? pending
      ? t(stalled ? "pz-calendar:sync.slow" : "pz-calendar:sync.pending")
      : data.state === "ok"
        ? "Calendly"
        : t("pz-calendar:sync.check")
    : t("pz-calendar:sync.connect");
  const connect = () => {
    if (token.trim()) change(() => calendarService.connect(token.trim()));
  };
  const isWorking = pending || data?.state === "ok";
  return (
    <>
      {asCard ? (
        <AppCard
          name="Calendly"
          icon={CalendarOutline}
          about={t("pz-connected-apps:personal.calendly")}
          state={data && (!data.connected ? "off" : isWorking ? "connected" : "attention")}
          account={data?.account}
          retry={status.error && !data ? () => status.mutate() : undefined}
          control={
            <Button
              variant={data?.connected ? "secondary" : "primary"}
              stretch="auto"
              size="md"
              label={t(data?.connected ? "pz-connected-apps:manage" : "pz-connected-apps:connect")}
              aria-label={t(data?.connected ? "pz-connected-apps:manage_app" : "pz-connected-apps:connect_app", {
                app: "Calendly",
              })}
              onClick={() => setOpen(true)}
            />
          }
        />
      ) : (
        <Button
          variant="secondary"
          stretch="auto"
          size="md"
          label={status.error ? "Calendly" : label}
          onClick={() => setOpen(true)}
        />
      )}
      {open && (
        <CalendarDialog
          title="Calendly"
          busy={busy}
          error={error}
          onClose={close}
          onSubmit={!status.error && data && !disconnect ? connect : undefined}
          actions={
            !status.error &&
            data &&
            !disconnect &&
            (!data.connected || token) && (
              <Button
                variant="primary"
                size="md"
                stretch="auto"
                type="submit"
                disabled={!token.trim()}
                loading={busy}
                label={t(data.connected ? "pz-calendar:sync.replace" : "pz-calendar:sync.connect")}
              />
            )
          }
        >
          {status.error ? (
            <CouldNotLoad title={t("pz-calendar:sync.failed")} retry={status.mutate} />
          ) : !data ? (
            <p role="status">{t("pz-calendar:loading")}</p>
          ) : disconnect ? (
            <>
              <p>{t("pz-calendar:sync.confirm")}</p>
              <Button
                variant="danger-outline"
                size="md"
                stretch="auto"
                loading={busy}
                label={t("pz-calendar:sync.disconnect")}
                onClick={() => change(calendarService.disconnect)}
              />
            </>
          ) : (
            <>
              {data.connected && (
                <>
                  <div className="flex flex-col gap-2 rounded-md bg-layer-2 p-3">
                    <bdi className="text-body-sm-medium text-primary">{data.account}</bdi>
                    <p role="status">
                      {t(pending && stalled ? "pz-calendar:sync.stalled" : `pz-calendar:sync.${data.state}`)}
                    </p>
                    {data.problem && !pending && data.state !== "ok" && (
                      <p role="alert" className="text-danger-primary">
                        {t(calendlyProblem(data.problem, true))}
                      </p>
                    )}
                    {data.last_ok_at && (
                      <p>{t("pz-calendar:sync.last", { time: momentText(data.last_ok_at, currentLocale, zone) })}</p>
                    )}
                    <p>{t("pz-calendar:sync.following", { count: data.following })}</p>
                    <div className="flex flex-wrap gap-2">
                      <Button
                        variant="primary"
                        size="md"
                        stretch="auto"
                        loading={busy}
                        label={t(stalled ? "pz-calendar:sync.refresh" : "pz-calendar:sync.now")}
                        disabled={(pending && !stalled) || data.state === "refused"}
                        onClick={() => (stalled ? void status.mutate() : change(calendarService.readNow))}
                      />
                      <Button
                        variant="secondary"
                        size="md"
                        stretch="auto"
                        disabled={busy}
                        label={t("pz-calendar:sync.disconnect")}
                        onClick={() => setDisconnect(true)}
                      />
                    </div>
                  </div>
                </>
              )}
              <p>{t("pz-calendar:sync.hint")}</p>
              <InputField
                size="lg"
                orientation="vertical"
                label={t(data.connected ? "pz-calendar:sync.new_token" : "pz-calendar:sync.token")}
                type="password"
                autoComplete="off"
                spellCheck={false}
                dir="ltr"
                maxLength={4000}
                value={token}
                onChange={(event) => {
                  setError("");
                  setToken(event.target.value);
                }}
                disabled={busy}
              />
            </>
          )}
        </CalendarDialog>
      )}
    </>
  );
}
