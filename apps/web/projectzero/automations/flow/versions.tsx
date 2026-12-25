// Copyright (c) 2023-present Plane Software, Inc. and contributors
// SPDX-License-Identifier: AGPL-3.0-only
// See the LICENSE file for details.

import { useState } from "react";
import { observer } from "mobx-react";
import useSWR from "swr";
import { Button } from "@makeplane/propel/components/button";
import { Loader } from "@plane/blocks/skeleton";
import { setToast } from "@plane/blocks/toast";
import { useTranslation } from "@plane/i18n";
import { useUser } from "@/hooks/store/user";
import { CouldNotLoad } from "@/projectzero/components/could-not-load";
import { dateAndTime } from "@/projectzero/i18n/dates";
import type { TPzError } from "@/projectzero/services/pz-api.service";
import type { Version } from "../model";
import { automation } from "../service";
import { Frame, input } from "./fields/frame";
import { isConflict, useFlowStore } from "./store";
import { Window } from "./window";

/** What was published before. An older one comes back as the draft, and nothing changes until it is published. */
export const VersionsWindow = observer(function VersionsWindow({ close }: { close: () => void }) {
  const { t } = useTranslation();
  const store = useFlowStore();
  const { data: user } = useUser();
  const { flow } = store;
  const [busy, setBusy] = useState<number | null>(null);
  const [error, setError] = useState("");
  const {
    data,
    error: missing,
    mutate,
  } = useSWR(user ? ["pz-automation-versions", user.id, flow.id, flow.published?.number] : null, () =>
    automation.versions(flow.id)
  );
  const restore = async ({ number }: Version) => {
    setBusy(number);
    setError("");
    try {
      await store.restore(number);
      setToast({ type: "success", title: t("pz-flow:versions.done", { n: number }) });
      close();
    } catch (problem) {
      if (isConflict(problem)) close();
      else setError((problem as TPzError).message || t("pz-common:try_again"));
      setBusy(null);
    }
  };
  const body = () => {
    if (missing) return <CouldNotLoad title={t("pz-flow:versions.could_not_load")} retry={mutate} />;
    if (!data)
      return (
        <Loader className="flex flex-col gap-2">
          <Loader.Item height="44px" />
          <Loader.Item height="44px" />
        </Loader>
      );
    if (!data.length) return <p className="text-body-sm-regular text-secondary">{t("pz-flow:versions.none")}</p>;
    return (
      <ul className="divide-y divide-subtle">
        {data.map((version) => (
          <li key={version.number} className="flex min-h-12 items-center gap-3 py-2">
            <span className="flex min-w-0 flex-1 flex-col">
              <span className="flex items-center gap-2 text-body-sm-medium text-primary">
                {t("pz-flow:versions.number", { n: version.number })}
                {version.live && (
                  <span className="rounded-sm bg-success-subtle px-1.5 text-caption-md-medium text-success-primary">
                    {t("pz-flow:versions.live")}
                  </span>
                )}
              </span>
              <span className="text-caption-md-regular text-tertiary [unicode-bidi:isolate]">
                {t("pz-flow:versions.by", { name: version.by.display_name, time: dateAndTime(version.at) })}
              </span>
            </span>
            {flow.can_edit && (!version.live || flow.changed) && (
              <Button
                variant="secondary"
                size="sm"
                stretch="auto"
                label={t("pz-flow:versions.restore")}
                aria-label={t("pz-flow:versions.restore_number", { n: version.number })}
                loading={busy === version.number}
                disabled={busy !== null || store.saved === "conflict"}
                onClick={() => void restore(version)}
              />
            )}
          </li>
        ))}
      </ul>
    );
  };
  return (
    <Window title={t("pz-flow:versions.title")} about={t("pz-flow:versions.about")} close={close} error={error}>
      {body()}
    </Window>
  );
});

/** A few words about what the automation is for. The list shows and finds them. */
export const AboutWindow = observer(function AboutWindow({ close }: { close: () => void }) {
  const { t } = useTranslation();
  const store = useFlowStore();
  const [text, setText] = useState(store.description);
  return (
    <Window
      title={t("pz-flow:about_it.title")}
      close={close}
      act={() => {
        store.setText({ description: text.trim() });
        close();
      }}
      actions={<Button type="submit" variant="primary" size="md" stretch="auto" label={t("save")} />}
    >
      <Frame id="pz-flow-about" label={t("pz-flow:about_it.label")} help={t("pz-flow:about_it.help")}>
        <textarea
          dir="auto"
          rows={3}
          maxLength={500}
          aria-label={t("pz-flow:about_it.label")}
          className={input}
          value={text}
          onChange={(event) => setText(event.target.value)}
        />
      </Frame>
    </Window>
  );
});
