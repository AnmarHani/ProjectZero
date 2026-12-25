// Copyright (c) 2023-present Plane Software, Inc. and contributors
// SPDX-License-Identifier: AGPL-3.0-only
// See the LICENSE file for details.

import { useEffect, useState } from "react";
import { observer } from "mobx-react";
import { Button } from "@makeplane/propel/components/button";
import { InputField } from "@makeplane/propel/components/input-field";
import { setToast } from "@plane/blocks/toast";
import { useTranslation } from "@plane/i18n";
import { cn } from "@plane/utils";
import type { TPzError } from "@/projectzero/services/pz-api.service";
import { Frame } from "../flow/fields/frame";
import { OneOf } from "../flow/fields/pick";
import { Window } from "../flow/window";
import type { Connection, ConnectionDraft, ConnectionKind, ConnectionNeed, Connections } from "../model";
import { automation } from "../service";
import { KindIcon, Standing } from "./look";
import { useConnections } from "./use-connections";

type Props = {
  known: Connections;
  /** The one to change. Without it a new one is made. */
  connection?: Connection;
  /** Only the kinds that a certain step takes. */
  source?: string;
  close: () => void;
  /** It is there and steps can name it, also when a check still finds something. */
  saved?: (row: Connection) => void;
};

const serversOf = (text: string) => text.split(/[\s,;،]+/).filter(Boolean);
/** Opened at the click itself, because browsers block a window that comes later. */
const openWindow = () => window.open("", "_blank", "popup,width=560,height=720");

/** Adds a connection to another service or changes one: first what it is, then what that service gave. */
export const ConnectionWindow = observer(function ConnectionWindow(props: Props) {
  const { known, connection, source, close, saved } = props;
  const { t } = useTranslation();
  const { keep } = useConnections();
  const kinds = known.kinds.filter((kind) => !source || kind.source === source);
  /** What is on the server by now. Whoever repairs a failed check changes this one and makes no second. */
  const [row, setRow] = useState(connection);
  const [kind, setKind] = useState<ConnectionKind | undefined>(() =>
    connection
      ? known.kinds.find((each) => each.kind === connection.kind)
      : kinds.length === 1 && kinds[0].available
        ? kinds[0]
        : undefined
  );
  if (!kind)
    return (
      <Window
        size="lg"
        title={t("pz-automation:connections.add")}
        about={t("pz-automation:connections.choose_kind")}
        close={close}
      >
        <ul className="grid gap-2 sm:grid-cols-2">
          {kinds.map((each) => (
            <li key={each.kind}>
              <button
                type="button"
                data-kind={each.kind}
                disabled={!each.available}
                onClick={() => setKind(each)}
                className={cn(
                  "flex size-full items-start gap-3 rounded-lg border border-subtle bg-surface-1 p-3 text-start",
                  each.available ? "hover:border-accent-strong" : "opacity-70"
                )}
              >
                <KindIcon kind={each.kind} />
                <span className="flex min-w-0 flex-col gap-0.5">
                  <span className="text-body-sm-medium text-primary">{each.label}</span>
                  <span className="text-caption-md-regular text-secondary">{each.text}</span>
                  {each.why && <span className="text-caption-md-regular text-warning-primary">{each.why.message}</span>}
                </span>
              </button>
            </li>
          ))}
        </ul>
      </Window>
    );
  return (
    <Details
      key={kind.kind}
      kind={kind}
      row={row}
      places={known.places}
      close={close}
      back={!row && kinds.length > 1 ? () => setKind(undefined) : undefined}
      keep={(next) => {
        setRow(next);
        void keep(next);
        saved?.(next);
      }}
    />
  );
});

type DetailsProps = {
  kind: ConnectionKind;
  row: Connection | undefined;
  places: Connections["places"];
  close: () => void;
  back?: () => void;
  keep: (row: Connection) => void;
};

function Details({ kind, row, places, close, back, keep }: DetailsProps) {
  const { t } = useTranslation();
  const { reload } = useConnections();
  const [typed, setTyped] = useState({
    name: row?.name ?? kind.label,
    hosts: row?.hosts.join(", ") ?? "",
    account: row?.account ?? "",
    secret: "",
  });
  const [place, setPlace] = useState("0");
  const [busy, setBusy] = useState(false);
  const [refused, setRefused] = useState<{ path?: string; message: string } | null>(null);
  /** Somebody signs in at the other service in a window of its own. */
  const [isAway, setIsAway] = useState(false);

  const needs = new Set<ConnectionNeed>(kind.needs);
  const hosts = serversOf(typed.hosts);
  const isElsewhere =
    !!row && (hosts.join() !== row.hosts.join() || typed.account.trim() !== row.account) && needs.has("hosts");
  // The server deletes a secret that was given for other servers.
  const isSecretLost = !!row?.secret_set && isElsewhere && !typed.secret;
  const change = (values: Partial<typeof typed>) => {
    setTyped({ ...typed, ...values });
    setRefused(null);
  };
  const problemOf = (key: string) => (refused?.path === key ? refused.message : undefined);

  const save = () => {
    const draft: ConnectionDraft = { name: typed.name.trim() };
    if (needs.has("hosts")) draft.hosts = hosts;
    if (needs.has("account")) draft.account = typed.account.trim();
    if (typed.secret) draft.secret = typed.secret.trim();
    return row
      ? automation.changeConnection(row.id, draft, row.updated_at)
      : automation.connect(kind.kind, places[Number(place)].place, draft);
  };
  const act = async () => {
    const opened = kind.sign_in ? openWindow() : null;
    setBusy(true);
    setRefused(null);
    try {
      const next = await save();
      keep(next);
      if (kind.sign_in) {
        const url = await automation.signIn(next.id);
        if (!opened) return setRefused({ message: t("pz-automation:connections.blocked") });
        opened.opener = null;
        opened.location.href = url;
        return setIsAway(true);
      }
      const checked = next.secret_set ? await automation.checkConnection(next.id) : next;
      keep(checked);
      setTyped((now) => ({ ...now, secret: "" }));
      if (checked.state !== "ok") return undefined;
      setToast({ type: "success", title: t("pz-automation:connections.works", { name: checked.name }) });
      close();
    } catch (problem) {
      opened?.close();
      const { message, details } = problem as TPzError;
      setRefused({
        path: typeof details.path === "string" ? details.path : undefined,
        message: message || t("pz-common:try_again"),
      });
    } finally {
      setBusy(false);
    }
    return undefined;
  };

  // The other window tells nothing, so the state is asked for when the person comes back.
  const id = row?.id;
  useEffect(() => {
    if (!isAway || !id) return undefined;
    const look = async () => {
      const found = (await reload())?.results.find((each) => each.id === id);
      if (found?.state !== "ok") return;
      setToast({ type: "success", title: t("pz-automation:connections.works", { name: found.name }) });
      close();
    };
    const ask = () => void look();
    window.addEventListener("focus", ask);
    const timer = setInterval(ask, 3000);
    return () => {
      window.removeEventListener("focus", ask);
      clearInterval(timer);
    };
  }, [isAway, id, reload, close, t]);

  const secretHelp = () => {
    if (isSecretLost) return t("pz-automation:connections.secret_lost");
    if (row?.secret_set) return t("pz-automation:connections.secret_kept");
    return t("pz-automation:connections.secret_about");
  };
  const isFilled =
    !!typed.name.trim() &&
    (!needs.has("hosts") || hosts.length > 0) &&
    (!needs.has("account") || !!typed.account.trim()) &&
    (!needs.has("secret") || !!typed.secret || (!!row?.secret_set && !isElsewhere));
  const action = kind.sign_in
    ? t(isAway ? "pz-automation:connections.sign_in_again" : "pz-automation:connections.sign_in_at", {
        name: kind.label,
      })
    : t(row ? "pz-automation:connections.save" : "pz-automation:connections.connect");
  return (
    <Window
      title={row ? row.name : kind.label}
      about={kind.text}
      close={close}
      busy={busy}
      error={refused && !["name", "hosts", "account", "secret"].includes(refused.path ?? "") ? refused.message : ""}
      act={isFilled ? () => void act() : undefined}
      actions={
        <>
          {back && (
            <Button
              variant="secondary"
              size="md"
              stretch="auto"
              label={t("common.back")}
              disabled={busy}
              onClick={back}
            />
          )}
          <Button
            type="submit"
            variant="primary"
            size="md"
            stretch="auto"
            label={action}
            loading={busy}
            disabled={!isFilled}
          />
        </>
      }
    >
      {row && !busy && row.state !== "ok" && !isAway && (
        <p role="status" className="rounded-md bg-warning-subtle px-3 py-2">
          <Standing row={row} />
        </p>
      )}
      {isAway && (
        <p role="status" className="rounded-md bg-layer-1 px-3 py-2 text-body-xs-regular text-secondary">
          {t("pz-automation:connections.away", { name: kind.label })}
        </p>
      )}
      <InputField
        size="lg"
        orientation="vertical"
        maxLength={100}
        dir="auto"
        label={t("pz-automation:connections.name")}
        description={t("pz-automation:connections.name_about")}
        value={typed.name}
        error={problemOf("name")}
        onChange={(event) => change({ name: event.target.value })}
      />
      {!row && places.length > 1 && (
        <Frame
          id="pz-connection-place"
          label={t("pz-automation:connections.place")}
          help={t("pz-automation:connections.place_about")}
        >
          <OneOf
            label={t("pz-automation:connections.place")}
            value={place}
            options={places.map(({ label }, at) => ({ id: String(at), name: label }))}
            onChange={setPlace}
          />
        </Frame>
      )}
      {needs.has("hosts") && (
        <InputField
          size="lg"
          orientation="vertical"
          dir="ltr"
          autoComplete="off"
          placeholder="api.example.com"
          label={t("pz-automation:connections.hosts")}
          description={t("pz-automation:connections.hosts_about")}
          value={typed.hosts}
          error={problemOf("hosts")}
          onChange={(event) => change({ hosts: event.target.value })}
        />
      )}
      {needs.has("account") && (
        <InputField
          size="lg"
          orientation="vertical"
          dir="ltr"
          autoComplete="off"
          maxLength={255}
          placeholder={kind.kind === "header" ? "X-Api-Key" : undefined}
          label={t(`pz-automation:connections.account.${kind.kind === "header" ? "header" : "basic"}`)}
          value={typed.account}
          error={problemOf("account")}
          onChange={(event) => change({ account: event.target.value })}
        />
      )}
      {needs.has("secret") && (
        <InputField
          size="lg"
          orientation="vertical"
          type="password"
          dir="ltr"
          autoComplete="new-password"
          maxLength={4000}
          label={t(`pz-automation:connections.secret.${kind.source === "http" ? kind.kind : "address"}`)}
          description={secretHelp()}
          value={typed.secret}
          error={problemOf("secret")}
          onChange={(event) => change({ secret: event.target.value })}
        />
      )}
    </Window>
  );
}
