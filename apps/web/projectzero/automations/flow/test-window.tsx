// Copyright (c) 2023-present Plane Software, Inc. and contributors
// SPDX-License-Identifier: AGPL-3.0-only
// See the LICENSE file for details.

import { useState } from "react";
import { observer } from "mobx-react";
import useSWR from "swr";
import { Button } from "@makeplane/propel/components/button";
import { Switch } from "@makeplane/propel/components/switch";
import { DateSelect } from "@plane/blocks/property-select";
import { useTranslation } from "@plane/i18n";
import { cn, getDate, renderFormattedPayloadDate } from "@plane/utils";
import { useUser, useUserProfile } from "@/hooks/store/user";
import type { TPzError } from "@/projectzero/services/pz-api.service";
import { automation, type Trial } from "../service";
import { stepOf } from "./graph";
import { Frame, input } from "./fields/frame";
import { NumberInput } from "./fields/time";
import { OneOf } from "./fields/pick";
import { useSpeaker } from "./say";
import { titleOf } from "./sentence";
import { useFlowStore } from "./store";
import { asked, triggersFor } from "./trial";
import { Window } from "./window";

type Asked = ReturnType<typeof asked>[number];
type Values = Record<string, unknown>;

/** The values that a start by hand asks for. */
export function AskedValues(props: {
  rows: Asked[];
  values: Values;
  set: (v: Values) => void;
  wrong: Record<string, string>;
}) {
  const { rows, values, set, wrong } = props;
  const { t } = useTranslation();
  const { data: profile } = useUserProfile();
  return rows.map(({ key, label, type, required }) => {
    const value = values[key];
    const name = label || key;
    const change = (next: unknown) => set({ ...values, [key]: next });
    const common = { "aria-label": name, className: input, dir: "auto", value: String(value ?? "") };
    if (type === "switch")
      return (
        <Frame
          key={key}
          id={`pz-ask-${key}`}
          label={name}
          aside={<Switch size="sm" aria-label={name} checked={value === true} onCheckedChange={change} />}
        />
      );
    return (
      <Frame
        key={key}
        id={`pz-ask-${key}`}
        label={name}
        required={required}
        problem={wrong[key] && t(wrong[key] === "required" ? "pz-flow:test.needed" : "pz-flow:test.unfit")}
      >
        {type === "long_text" && <textarea rows={3} {...common} onChange={(e) => change(e.target.value)} />}
        {type === "text" && <input {...common} onChange={(e) => change(e.target.value)} />}
        {type === "number" && <NumberInput label={name} value={value} onChange={change} />}
        {type === "date" && (
          <DateSelect
            value={getDate(value as string) ?? null}
            onChange={(date) => change(renderFormattedPayloadDate(date) || undefined)}
            placeholder={t("pz-flow:date.choose")}
            weekStartsOn={profile?.start_of_the_week}
            variant="select-lg"
            className="w-full"
          />
        )}
      </Frame>
    );
  });
}

const TYPED = "typed";

type Props = {
  /** The step that the test stops at, or nothing for a test of everything. */
  until?: string;
  start: (trial: Trial) => Promise<void>;
  close: () => void;
};

/** What a test begins with: a recent task or request, some values, or the data of a call. */
export const TestWindow = observer(function TestWindow({ until, start, close }: Props) {
  const { t } = useTranslation();
  const store = useFlowStore();
  const speaker = useSpeaker();
  const { data: user } = useUser();
  const { graph, kinds, trial: last } = store;
  const triggers = triggersFor(store, until);
  const [chosen, setChosen] = useState(
    triggers.some(({ id }) => id === last?.trigger) ? last!.trigger : triggers[0]?.id
  );
  const step = stepOf(graph, chosen);
  const kind = step && kinds.get(step.kind);
  const about = kind?.about;
  const isSame = last?.trigger === chosen;
  const [item, setItem] = useState(isSame ? (last?.item ?? "") : "");
  const [code, setCode] = useState("");
  const [values, setValues] = useState<Values>(isSame && about === "input" ? ((last?.input as Values) ?? {}) : {});
  const [body, setBody] = useState(
    isSame && about === "body" ? JSON.stringify(last?.input ?? {}, null, 2) : '{\n  "name": "Example"\n}'
  );
  // Never remembered: whoever changes something for real decides it each time.
  const [isReal, setIsReal] = useState(false);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [wrong, setWrong] = useState<Record<string, string>>({});
  const isAboutItem = about === "task" || about === "request";
  const recent = useSWR(
    user && step && isAboutItem
      ? ["pz-automation-recent", user.id, store.flow.id, step.id, JSON.stringify(step.params)]
      : null,
    // The server looks at the saved draft, which must have this trigger.
    async () => {
      await store.save();
      return automation.recentItems(store.flow.id, chosen!);
    },
    { shouldRetryOnError: false, revalidateOnFocus: false }
  );
  const items = recent.data ?? [];
  const isTyped = item === TYPED || (!recent.isLoading && !items.length);
  const chosenItem = isTyped ? code.trim() : item || items[0]?.id || "";

  const act = async () => {
    if (!step || busy) return;
    const trial: Trial = { trigger: step.id, preview: !isReal, until };
    if (isAboutItem) {
      if (!chosenItem) return setError(t(`pz-flow:test.choose_${about}`));
      trial.item = chosenItem;
    }
    if (about === "input") trial.input = values;
    if (about === "body") {
      try {
        trial.input = JSON.parse(body) as unknown;
      } catch {
        return setError(t("pz-flow:json.broken"));
      }
    }
    setBusy(true);
    setError("");
    setWrong({});
    try {
      await start(trial);
    } catch (problem) {
      const { code: reason, message, details } = problem as TPzError;
      const fields = (details as { fields?: Record<string, string> } | undefined)?.fields;
      if (reason === "invalid_input" && fields) setWrong(fields);
      else setError(message || t("pz-common:try_again"));
      setBusy(false);
    }
  };

  return (
    <Window
      title={t(until ? "pz-flow:test.step" : "pz-flow:test.title")}
      about={t("pz-flow:test.about")}
      close={close}
      busy={busy}
      error={error}
      act={() => void act()}
      actions={
        <Button
          type="submit"
          variant="primary"
          size="md"
          stretch="auto"
          label={t("pz-flow:test.start")}
          loading={busy}
          disabled={!step}
        />
      }
    >
      {triggers.length > 1 && (
        <Frame id="pz-test-trigger" label={t("pz-flow:test.trigger_label")}>
          <OneOf
            label={t("pz-flow:test.trigger_label")}
            value={chosen}
            options={triggers.map((each) => ({
              id: each.id,
              name: titleOf(each, speaker),
            }))}
            onChange={(id) => {
              setChosen(id);
              setItem("");
            }}
          />
        </Frame>
      )}
      {!step && <p className="text-body-sm-regular text-secondary">{t("pz-flow:test.no_trigger")}</p>}
      {isAboutItem && (
        <Frame
          id="pz-test-item"
          label={t(`pz-flow:test.with_${about}`)}
          help={!recent.isLoading && !items.length ? t("pz-flow:test.none_recent") : undefined}
        >
          {recent.isLoading ? (
            <p role="status" className="text-body-xs-regular text-tertiary">
              {t("pz-flow:loading")}
            </p>
          ) : (
            items.length > 0 && (
              <OneOf
                label={t(`pz-flow:test.with_${about}`)}
                value={item || items[0].id}
                options={[
                  ...items.map(({ id, code: number, title }) => ({ id, name: `${number} ${title}` })),
                  { id: TYPED, name: t("pz-flow:item.by_number") },
                ]}
                onChange={setItem}
              />
            )
          )}
          {isTyped && !recent.isLoading && (
            <input
              dir="ltr"
              className={cn(input, "uppercase")}
              aria-label={t("pz-flow:item.number")}
              placeholder={about === "request" ? "IT-42" : "WEB-12"}
              value={code}
              onChange={(event) => setCode(event.target.value)}
            />
          )}
        </Frame>
      )}
      {about === "input" && step && (
        <AskedValues rows={asked(step, kind)} values={values} set={setValues} wrong={wrong} />
      )}
      {about === "body" && (
        <Frame id="pz-test-body" label={t("pz-flow:test.body")} help={t("pz-flow:test.body_about")}>
          <textarea
            dir="ltr"
            rows={7}
            spellCheck={false}
            aria-label={t("pz-flow:test.body")}
            className={`${input} font-code`}
            value={body}
            onChange={(event) => setBody(event.target.value)}
          />
        </Frame>
      )}
      {step && (
        <Frame
          id="pz-test-real"
          label={t("pz-flow:test.real")}
          help={t(isReal ? "pz-flow:test.real_about" : "pz-flow:test.preview_about")}
          aside={<Switch size="sm" aria-label={t("pz-flow:test.real")} checked={isReal} onCheckedChange={setIsReal} />}
        />
      )}
    </Window>
  );
});

/** Starts the live version by hand. */
export const StartWindow = observer(function StartWindow(props: {
  rows: Asked[];
  start: (values: Values) => Promise<void>;
  close: () => void;
}) {
  const { t } = useTranslation();
  const [values, setValues] = useState<Values>({});
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [wrong, setWrong] = useState<Record<string, string>>({});
  const act = async () => {
    setBusy(true);
    setError("");
    setWrong({});
    try {
      await props.start(values);
    } catch (problem) {
      const { message, details } = problem as TPzError;
      const fields = (details as { fields?: Record<string, string> } | undefined)?.fields;
      if (fields) setWrong(fields);
      else setError(message || t("pz-common:try_again"));
      setBusy(false);
    }
  };
  return (
    <Window
      title={t("pz-flow:start.title")}
      about={t("pz-flow:start.about")}
      close={props.close}
      busy={busy}
      error={error}
      act={() => void act()}
      actions={
        <Button
          type="submit"
          variant="primary"
          size="md"
          stretch="auto"
          label={t("pz-flow:start.now")}
          loading={busy}
        />
      }
    >
      <AskedValues rows={props.rows} values={values} set={setValues} wrong={wrong} />
    </Window>
  );
});
