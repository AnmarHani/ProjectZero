// SPDX-License-Identifier: AGPL-3.0-only

import { useState } from "react";
import type { ReactNode } from "react";
import { AnchorButton } from "@makeplane/propel/components/anchor-button";
import { Button } from "@makeplane/propel/components/button";
import { Icon } from "@makeplane/propel/components/icon";
import { InputField } from "@makeplane/propel/components/input-field";
import { SwitchField } from "@makeplane/propel/components/switch-field";
import { TextAreaField } from "@makeplane/propel/components/text-area-field";
import { CopyOutline, GlobeOutline, LinkOutline, LockOutline, MembersOutline } from "@makeplane/propel/icons";
import { ConfirmDialog } from "@plane/blocks/dialog";
import { setToast } from "@plane/blocks/toast";
import { useTranslation } from "@plane/i18n";
import { copyTextToClipboard } from "@plane/utils";
import { ProjectZeroAudiencePicker } from "@/projectzero/components/audience-picker";
import { useReason } from "@/projectzero/components/reason-dialog";
import { dateAndTime } from "@/projectzero/i18n/dates";
import type { TEntry, TEntryKind } from "@/projectzero/services/access.service";
import { NumberSetting, Tiles } from "../editor/fields";
import { formService } from "../form.service";
import type { TChange } from "../form.service";
import type { TForm, TSettings, TWho } from "../types";
import { useRefusal } from "../use-forms";
import { QrPicture } from "./qr-picture";

const PEOPLE: TEntryKind[] = ["person", "team", "department"];
const WHO = { anybody: GlobeOutline, signed_in: LockOutline, chosen: MembersOutline };

type Props = {
  form: TForm;
  onChanged: (form: TForm) => void;
  isPublishing: boolean;
  onPublish: () => void;
};

/** Who answers, how they get there, and what is kept of them. Every choice is saved at once. */
export function ShareTab({ form, onChanged, isPublishing, onPublish }: Props) {
  const { t } = useTranslation();
  const refuse = useRefusal();
  const { withReason, reasonDialog } = useReason();
  const { settings } = form;

  const change = async (next: TChange) => {
    try {
      const saved = await withReason((reason) => formService.change(form.id, { ...next, reason }));
      if (saved) onChanged(saved);
      return !!saved;
    } catch (error) {
      refuse(error);
      // What was refused is taken back on the screen.
      onChanged({ ...form });
      return false;
    }
  };
  const set = (next: Partial<TSettings>) => change({ settings: next });
  const isPublic = settings.who === "anybody";

  return (
    <div className="mx-auto flex w-full max-w-3xl flex-col gap-4 px-page-x py-6">
      <Address form={form} change={change} isPublishing={isPublishing} onPublish={onPublish} />

      <Card title={t("pz-questionnaires:share.who")}>
        <Who form={form} change={change} />
      </Card>

      <Card title={t("pz-questionnaires:share.names")}>
        <Tiles
          label={t("pz-questionnaires:share.names")}
          columns="sm:grid-cols-2"
          value={settings.anonymous ? "anonymous" : "named"}
          disabled={form.answers > 0}
          options={[
            {
              value: "named",
              label: t(`pz-questionnaires:share.${isPublic ? "no_account" : "named"}`),
              text: t(`pz-questionnaires:share.${isPublic ? "no_account_text" : "named_text"}`),
            },
            {
              value: "anonymous",
              label: t("pz-questionnaires:share.anonymous"),
              text: t("pz-questionnaires:share.anonymous_text"),
            },
          ]}
          onChange={(value) => void set({ anonymous: value === "anonymous" })}
        />
        {form.answers > 0 && (
          <p className="text-body-xs-regular text-secondary">{t("pz-questionnaires:share.names_fixed")}</p>
        )}
        {!(isPublic && settings.anonymous) && (
          <Switches>
            {!isPublic && (
              <SwitchField
                size="md"
                switchSize="sm"
                label={t("pz-questionnaires:share.once")}
                description={settings.anonymous ? t("pz-questionnaires:share.once_anonymous") : undefined}
                checked={settings.once}
                disabled={settings.change}
                onCheckedChange={(once) => void set({ once })}
              />
            )}
            {!isPublic && !settings.anonymous && (
              <SwitchField
                size="md"
                switchSize="sm"
                label={t("pz-questionnaires:share.change")}
                checked={settings.change}
                onCheckedChange={(isOn) => void set({ change: isOn })}
              />
            )}
            {!settings.anonymous && (
              <SwitchField
                size="md"
                switchSize="sm"
                label={t("pz-questionnaires:share.copy_to_them")}
                description={isPublic ? t("pz-questionnaires:share.copy_public") : undefined}
                checked={settings.copy}
                onCheckedChange={(copy) => void set({ copy })}
              />
            )}
          </Switches>
        )}
      </Card>

      <Card title={t("pz-questionnaires:share.when")}>
        <When key={`${settings.opens_at}${settings.closes_at}`} settings={settings} set={set} />
      </Card>

      {form.draft.quiz === "later" && form.state !== "draft" && (
        <Card title={t("pz-questionnaires:share.results")}>
          <Switches>
            <SwitchField
              size="md"
              switchSize="sm"
              label={t("pz-questionnaires:share.show_results")}
              description={t("pz-questionnaires:share.show_results_text")}
              checked={form.results_shown}
              onCheckedChange={(results_shown) => void change({ results_shown })}
            />
          </Switches>
        </Card>
      )}

      {form.state === "open" && <Invite form={form} onChanged={onChanged} withReason={withReason} />}

      <Card title={t("pz-questionnaires:share.notify")}>
        <Tiles
          label={t("pz-questionnaires:share.notify")}
          columns="sm:grid-cols-3"
          value={settings.notify}
          options={(["off", "each", "daily"] as const)
            .filter((value) => value !== "each" || !settings.anonymous)
            .map((value) => ({ value, label: t(`pz-questionnaires:share.notices.${value}`) }))}
          onChange={(notify) => void set({ notify })}
        />
      </Card>

      {form.is_mine && <Team form={form} change={change} />}
      {reasonDialog}
    </div>
  );
}

const Card = ({ title, text, children }: { title: string; text?: string; children: ReactNode }) => (
  <section className="flex flex-col gap-3 rounded-lg border border-subtle bg-surface-1 p-4 sm:p-5">
    <div>
      <h2 className="text-body-md-semibold text-primary">{title}</h2>
      {text && <p className="text-body-sm-regular text-secondary">{text}</p>}
    </div>
    {children}
  </section>
);

/** The field brings 8 px of its own. */
const Switches = ({ children }: { children: ReactNode }) => <div className="-mx-2 flex flex-col">{children}</div>;

type TChanger = (change: TChange) => Promise<boolean>;

function Address({ form, change, isPublishing, onPublish }: Omit<Props, "onChanged"> & { change: TChanger }) {
  const { t } = useTranslation();
  const [isAsking, setIsAsking] = useState(false);
  const [isBusy, setIsBusy] = useState(false);
  if (form.state === "draft")
    return (
      <Card title={t("pz-questionnaires:share.draft")} text={t("pz-questionnaires:share.draft_text")}>
        <div>
          <Button
            variant="primary"
            size="lg"
            stretch="auto"
            label={t("pz-questionnaires:publish")}
            loading={isPublishing}
            onClick={onPublish}
          />
        </div>
      </Card>
    );
  const copy = async () => {
    await copyTextToClipboard(form.address);
    setToast({ type: "success", title: t("pz-questionnaires:share.copied") });
  };
  const isOpen = form.state !== "closed";
  return (
    <section className="flex flex-col gap-5 rounded-lg border border-subtle bg-surface-1 p-4 sm:flex-row sm:items-start sm:p-5">
      <div className="flex min-w-0 flex-1 flex-col gap-3">
        <h2 className="text-body-md-semibold text-primary">{t(`pz-questionnaires:share.state.${form.state}`)}</h2>
        <div className="flex min-w-0 items-center gap-2 rounded-lg border border-subtle bg-layer-1 py-1.5 ps-3 pe-1.5">
          <Icon icon={LinkOutline} tint="tertiary" />
          <input
            readOnly
            dir="ltr"
            aria-label={t("pz-questionnaires:share.address")}
            className="min-w-0 flex-1 truncate bg-transparent text-body-sm-regular text-primary outline-none"
            value={form.address}
            onFocus={(event) => event.target.select()}
          />
          <Button
            variant="primary"
            size="md"
            stretch="auto"
            icon={<Icon icon={CopyOutline} />}
            label={t("pz-questionnaires:share.copy")}
            onClick={() => void copy()}
          />
        </div>
        <Switches>
          <SwitchField
            size="md"
            switchSize="sm"
            label={t("pz-questionnaires:share.open")}
            checked={isOpen}
            onCheckedChange={(is_open) => void change({ is_open })}
          />
        </Switches>
        <div className="flex flex-wrap gap-2">
          <AnchorButton
            variant="secondary"
            size="md"
            external
            label={t("pz-questionnaires:share.visit")}
            href={form.address}
          />
          <Button
            variant="ghost"
            size="md"
            stretch="auto"
            label={t("pz-questionnaires:share.new_address")}
            onClick={() => setIsAsking(true)}
          />
        </div>
      </div>
      <QrPicture address={form.address} name={form.name} />
      <ConfirmDialog
        isOpen={isAsking}
        isSubmitting={isBusy}
        variant="primary"
        title={t("pz-questionnaires:share.new_address_title")}
        content={t("pz-questionnaires:share.new_address_text")}
        primaryButtonText={{
          default: t("pz-questionnaires:share.new_address"),
          loading: t("pz-questionnaires:share.new_address"),
        }}
        handleClose={() => setIsAsking(false)}
        handleSubmit={() => {
          setIsBusy(true);
          void change({ new_address: true }).then(() => {
            setIsBusy(false);
            setIsAsking(false);
            return undefined;
          });
        }}
      />
    </section>
  );
}

function Who({ form, change }: { form: TForm; change: TChanger }) {
  const { t } = useTranslation();
  const [who, setWho] = useState<TWho>(form.settings.who);
  const [people, setPeople] = useState<TEntry[]>(form.lists.answer);
  const [isBusy, setIsBusy] = useState(false);
  const save = async (next: TWho) => {
    setIsBusy(true);
    const isSaved = await change({ settings: { who: next }, ...(next === "chosen" && { audience: people }) });
    if (!isSaved) setWho(form.settings.who);
    setIsBusy(false);
  };
  return (
    <>
      <Tiles
        label={t("pz-questionnaires:share.who")}
        columns="sm:grid-cols-3"
        value={who}
        disabled={isBusy}
        options={(["signed_in", "chosen", "anybody"] as const).map((value) => ({
          value,
          label: t(`pz-questionnaires:list.who.${value}`),
          icon: (
            <span className={who === value ? "text-accent-primary" : "text-icon-tertiary"}>
              <Icon icon={WHO[value]} tint="inherit" />
            </span>
          ),
          disabled: value === "anybody" && !form.public_forms,
        }))}
        onChange={(next) => {
          setWho(next);
          // For chosen people one says who first.
          if (next !== "chosen" || people.length) void save(next);
        }}
      />
      {!form.public_forms && (
        <p className="text-body-xs-regular text-secondary">{t("pz-questionnaires:share.not_public")}</p>
      )}
      {who === "anybody" && (
        <p className="text-body-xs-regular text-secondary">{t("pz-questionnaires:share.public_text")}</p>
      )}
      {who === "chosen" && (
        <div className="flex flex-col gap-3">
          <ProjectZeroAudiencePicker
            label={t("pz-questionnaires:share.chosen")}
            kinds={PEOPLE}
            value={people}
            onChange={setPeople}
            disabled={isBusy}
          />
          <div>
            <Button
              variant="primary"
              size="md"
              stretch="auto"
              label={t("pz-questionnaires:save")}
              loading={isBusy}
              disabled={!people.length || people === form.lists.answer}
              onClick={() => void save("chosen")}
            />
          </div>
        </div>
      )}
    </>
  );
}

/** What the field for a day and a time shows, in the time of the browser. */
const toField = (moment: string | null) => {
  if (!moment) return "";
  const date = new Date(moment);
  return new Date(date.getTime() - date.getTimezoneOffset() * 60_000).toISOString().slice(0, 16);
};

function When({ settings, set }: { settings: TSettings; set: (next: Partial<TSettings>) => Promise<boolean> }) {
  const { t } = useTranslation();
  const [most, setMost] = useState(settings.most);
  const [closedText, setClosedText] = useState(settings.closed_text);
  return (
    <>
      <div className="grid gap-3 sm:grid-cols-3">
        {(["opens_at", "closes_at"] as const).map((key) => (
          <InputField
            key={key}
            size="lg"
            orientation="vertical"
            type="datetime-local"
            label={t(`pz-questionnaires:share.${key}`)}
            defaultValue={toField(settings[key])}
            onBlur={(event) => {
              const { value } = event.currentTarget;
              if (value !== toField(settings[key])) void set({ [key]: value ? new Date(value).toISOString() : null });
            }}
          />
        ))}
        <div onBlur={() => most !== settings.most && void set({ most })}>
          <NumberSetting
            label={t("pz-questionnaires:share.most")}
            value={most}
            min={1}
            max={100_000}
            onChange={setMost}
          />
        </div>
      </div>
      <TextAreaField
        size="lg"
        label={t("pz-questionnaires:share.closed_text")}
        hint={t("pz-questionnaires:share.closed_text_hint")}
        placeholder={t("pz-questionnaires:share.closed_text_example")}
        rows={2}
        maxLength={2000}
        value={closedText}
        onChange={(event) => setClosedText(event.target.value)}
        onBlur={() => closedText !== settings.closed_text && void set({ closed_text: closedText })}
      />
    </>
  );
}

type TInvite = { form: TForm; onChanged: Props["onChanged"]; withReason: ReturnType<typeof useReason>["withReason"] };

function Invite({ form, onChanged, withReason }: TInvite) {
  const { t } = useTranslation();
  const refuse = useRefusal();
  const [people, setPeople] = useState<TEntry[]>([]);
  const [message, setMessage] = useState("");
  const [busy, setBusy] = useState<"invite" | "remind" | null>(null);
  const isChosen = form.settings.who === "chosen";
  const wasToday = !!form.reminded_at && Date.now() - Date.parse(form.reminded_at) < 24 * 60 * 60 * 1000;

  const run = async (what: "invite" | "remind") => {
    setBusy(what);
    try {
      const done = await withReason(() =>
        what === "invite" ? formService.invite(form.id, people, message.trim()) : formService.remind(form.id)
      );
      if (done) {
        setToast({ type: "success", title: t(`pz-questionnaires:invite.${what}_done`, { count: done.told }) });
        onChanged(await formService.one(form.id));
        if (what === "invite") {
          setPeople([]);
          setMessage("");
        }
      }
    } catch (error) {
      refuse(error);
    }
    setBusy(null);
  };

  return (
    <Card title={t("pz-questionnaires:invite.title")} text={t("pz-questionnaires:invite.text")}>
      <ProjectZeroAudiencePicker
        label={t("pz-questionnaires:invite.who")}
        hint={isChosen ? t("pz-questionnaires:invite.all_chosen") : undefined}
        kinds={PEOPLE}
        value={people}
        onChange={setPeople}
        disabled={!!busy}
      />
      <TextAreaField
        size="lg"
        label={t("pz-questionnaires:invite.message")}
        rows={2}
        maxLength={500}
        value={message}
        disabled={!!busy}
        onChange={(event) => setMessage(event.target.value)}
      />
      <div className="flex flex-wrap items-center gap-3">
        <Button
          variant="primary"
          size="md"
          stretch="auto"
          label={t("pz-questionnaires:invite.send")}
          loading={busy === "invite"}
          disabled={(!people.length && !isChosen) || !!busy}
          onClick={() => void run("invite")}
        />
        {!form.settings.anonymous && form.waiting > 0 && (
          <span className="flex flex-wrap items-center gap-2 text-body-sm-regular text-secondary">
            {wasToday
              ? t("pz-questionnaires:invite.reminded", {
                  time: dateAndTime(form.reminded_at!),
                })
              : t("pz-questionnaires:invite.waiting", { count: form.waiting })}
            <Button
              variant="secondary"
              size="md"
              stretch="auto"
              label={t("pz-questionnaires:invite.remind")}
              loading={busy === "remind"}
              disabled={wasToday || !!busy}
              onClick={() => void run("remind")}
            />
          </span>
        )}
      </div>
    </Card>
  );
}

function Team({ form, change }: { form: TForm; change: TChanger }) {
  const { t } = useTranslation();
  const [edit, setEdit] = useState(form.lists.edit);
  const [read, setRead] = useState(form.lists.read);
  const [isBusy, setIsBusy] = useState(false);
  const isSame = edit === form.lists.edit && read === form.lists.read;
  const save = async () => {
    setIsBusy(true);
    await change({ sharing: { edit, read } });
    setIsBusy(false);
  };
  return (
    <Card title={t("pz-questionnaires:team.title")} text={t("pz-questionnaires:team.text")}>
      <ProjectZeroAudiencePicker
        label={t("pz-questionnaires:team.edit")}
        kinds={PEOPLE}
        value={edit}
        onChange={setEdit}
        disabled={isBusy}
      />
      <ProjectZeroAudiencePicker
        label={t("pz-questionnaires:team.read")}
        kinds={PEOPLE}
        value={read}
        onChange={setRead}
        disabled={isBusy}
      />
      {!isSame && (
        <div>
          <Button
            variant="primary"
            size="md"
            stretch="auto"
            label={t("pz-questionnaires:save")}
            loading={isBusy}
            onClick={() => void save()}
          />
        </div>
      )}
    </Card>
  );
}
