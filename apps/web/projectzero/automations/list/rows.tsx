// Copyright (c) 2023-present Plane Software, Inc. and contributors
// SPDX-License-Identifier: AGPL-3.0-only
// See the LICENSE file for details.

import { useState } from "react";
import { observer } from "mobx-react";
import Link from "next/link";
import { useNavigate } from "react-router";
import { Icon } from "@makeplane/propel/components/icon";
import { IconButton } from "@makeplane/propel/components/icon-button";
import { Menu, MenuContent, MenuItem, MenuTrigger } from "@makeplane/propel/components/menu";
import { Switch } from "@makeplane/propel/components/switch";
import { Tooltip } from "@makeplane/propel/components/tooltip";
import {
  CopyOutline,
  DeleteOutline,
  EditOutline,
  MoreHorizontalOutline,
  WarningTriangleFilled,
} from "@makeplane/propel/icons";
import { ConfirmDialog } from "@plane/blocks/dialog";
import { setToast } from "@plane/blocks/toast";
import { useTranslation } from "@plane/i18n";
import { useUser } from "@/hooks/store/user";
import { dateAndTime, sinceText } from "@/projectzero/i18n/dates";
import type { TPzError } from "@/projectzero/services/pz-api.service";
import type { Kinds } from "../flow/graph";
import { OutcomeIcon } from "../flow/run-look";
import { scopeKey, type Choice, type Row } from "../model";
import { automation } from "../service";
import { Strip } from "./drawing";

type Props = {
  workspaceSlug: string;
  rows: Row[];
  places: Choice[];
  kinds: Kinds;
  changed: () => void;
};

/** Automations, one line each. The library shows them all, and the settings of a project show its own. */
export const Rows = observer(function Rows({ workspaceSlug, rows, places, kinds, changed }: Props) {
  const { t } = useTranslation();
  const { data: user } = useUser();
  const [leaving, setLeaving] = useState<Row | null>(null);
  const [busy, setBusy] = useState(false);
  const names = new Map(places.map(({ id, name }) => [id, name]));
  const remove = async () => {
    setBusy(true);
    try {
      await automation.remove(leaving!.id);
      setToast({ type: "success", title: t("pz-flow:remove.done") });
      setLeaving(null);
      changed();
    } catch (error) {
      setToast({ type: "error", title: (error as TPzError).message || t("pz-common:try_again") });
    } finally {
      setBusy(false);
    }
  };
  return (
    <>
      <ul aria-label={t("pz-automation:title")} className="divide-y divide-subtle rounded-lg border border-subtle">
        {rows.map((row) => (
          <AutomationRow
            key={row.id}
            row={row}
            me={user?.id}
            // Among the automations of a single place its name would stand in every row.
            place={places.length > 1 ? names.get(scopeKey(row.place)) : undefined}
            href={`/${workspaceSlug}/automations/${row.id}/`}
            kinds={kinds}
            changed={changed}
            remove={() => setLeaving(row)}
          />
        ))}
      </ul>
      <ConfirmDialog
        isOpen={!!leaving}
        title={t("pz-flow:remove.title")}
        content={t("pz-automation:remove_text", { name: leaving?.name ?? "" })}
        primaryButtonText={{ default: t("common.delete"), loading: t("common.delete") }}
        isSubmitting={busy}
        handleClose={() => setLeaving(null)}
        handleSubmit={remove}
      />
    </>
  );
});

type RowProps = {
  row: Row;
  me: string | undefined;
  place?: string;
  href: string;
  kinds: Kinds;
  changed: () => void;
  remove: () => void;
};

function AutomationRow({ row, me, place, href, kinds, changed, remove }: RowProps) {
  const { t, currentLocale } = useTranslation();
  const navigate = useNavigate();
  const [busy, setBusy] = useState(false);
  const { last_run: last, stopped_because: reason } = row;
  const isOn = row.state === "on";
  const isPaused = row.state === "paused" && reason && reason !== "by_hand";
  const act = async (what: () => Promise<void>) => {
    setBusy(true);
    try {
      await what();
    } catch (error) {
      const { code, message } = error as TPzError;
      setToast({ type: "error", title: message || t("pz-common:try_again") });
      // What is missing can only be seen and mended on the canvas.
      if (code === "not_published" || code === "needs_publishing" || code === "has_problems") void navigate(href);
    } finally {
      setBusy(false);
    }
  };
  const toggle = (on: boolean) =>
    void act(async () => {
      await automation.setState(row.id, on ? "on" : "off");
      changed();
    });
  const duplicate = () =>
    void act(async () => {
      const { graph, description, name } = await automation.load(row.id);
      const copy = await automation.create(row.place, {
        name: t("pz-flow:copy_of", { name }).slice(0, 100),
        description,
        graph,
      });
      void navigate(href.replace(row.id, copy.id));
    });
  const about =
    row.description || (row.author.id === me ? "" : t("pz-automation:runs_for", { name: row.author.display_name }));
  return (
    <li
      data-automation={row.id}
      className="relative flex items-center gap-x-4 gap-y-2 px-4 py-3 first:rounded-t-lg last:rounded-b-lg hover:bg-layer-transparent-hover max-md:flex-wrap"
    >
      <span className="relative z-1 flex">
        <Tooltip
          label={t(isOn ? "pz-automation:on" : isPaused ? `pz-automation:reason.${reason}` : "pz-automation:off")}
        >
          <Switch
            size="md"
            aria-label={t("pz-automation:switch", { name: row.name })}
            checked={isOn}
            disabled={!row.can_edit || busy}
            onCheckedChange={toggle}
          />
        </Tooltip>
      </span>
      <span className="flex min-w-0 flex-1 flex-col max-md:basis-[calc(100%-7rem)]">
        <span className="flex items-center gap-2">
          <Link
            href={href}
            className="truncate rounded-sm text-body-sm-medium text-primary after:absolute after:inset-0 focus-visible:outline-none focus-visible:after:rounded-lg focus-visible:after:outline-2 focus-visible:after:outline-accent-strong max-md:line-clamp-2 max-md:whitespace-normal"
          >
            <bdi>{row.name}</bdi>
          </Link>
          {isPaused && (
            <span className="shrink-0 rounded-sm bg-warning-subtle px-1.5 text-caption-md-medium text-warning-primary">
              {t("pz-automation:paused")}
            </span>
          )}
          {row.problems > 0 && !isPaused && (
            <WarningTriangleFilled
              role="img"
              aria-label={t("pz-flow:problems.count", { n: row.problems })}
              className="size-3.5 shrink-0 text-warning-primary"
            />
          )}
        </span>
        <span className="flex min-w-0 gap-x-3 text-caption-md-regular text-tertiary max-md:flex-col">
          {place && <bdi className="max-w-full shrink-0 truncate">{place}</bdi>}
          {about && <bdi className="truncate">{about}</bdi>}
        </span>
      </span>
      <span className="w-52 shrink-0 max-md:order-last max-md:w-auto max-md:flex-1">
        <Strip steps={row.steps} kinds={kinds} />
      </span>
      <span
        className="flex w-40 shrink-0 items-center gap-1.5 text-caption-md-regular text-tertiary max-md:order-last max-md:w-auto"
        title={last ? dateAndTime(last.at) : undefined}
      >
        {last ? (
          <>
            <OutcomeIcon outcome={last.outcome} />
            <span className="truncate">
              {t("pz-automation:last_run", {
                outcome: t(`pz-flow:outcome.${last.outcome}`),
                time: sinceText(last.at, currentLocale),
              })}
            </span>
          </>
        ) : (
          t("pz-automation:no_runs")
        )}
      </span>
      <span className="relative z-1">
        <Menu>
          <MenuTrigger
            render={
              <IconButton
                variant="ghost"
                size="md"
                aria-label={t("pz-automation:more", { name: row.name })}
                icon={<Icon icon={MoreHorizontalOutline} />}
              />
            }
          />
          <MenuContent align="end">
            <MenuItem
              label={t(row.can_edit ? "pz-automation:edit" : "pz-automation:open")}
              icon={<Icon icon={EditOutline} />}
              onClick={() => void navigate(href)}
            />
            <MenuItem
              label={t("pz-flow:duplicate")}
              icon={<Icon icon={CopyOutline} />}
              disabled={busy}
              onClick={duplicate}
            />
            {row.can_edit && (
              <MenuItem
                label={t("common.delete")}
                icon={<Icon icon={DeleteOutline} />}
                variant="danger"
                onClick={remove}
              />
            )}
          </MenuContent>
        </Menu>
      </span>
    </li>
  );
}
