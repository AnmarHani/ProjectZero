// SPDX-License-Identifier: AGPL-3.0-only

import { useEffect, useRef, useState } from "react";
import type { FormEvent } from "react";
import { isEmpty, isEqual, pick } from "lodash-es";
import useSWR from "swr";
import { Button } from "@makeplane/propel/components/button";
import { InputField } from "@makeplane/propel/components/input-field";
import { EmptyStateCompact } from "@plane/blocks/empty-state";
import { Loader } from "@plane/blocks/skeleton";
import { setToast } from "@plane/blocks/toast";
import { API_BASE_URL } from "@plane/constants";
import { useTranslation } from "@plane/i18n";
import type { IWorkspace } from "@plane/types";
import { loadBrand, useBrand } from "@plane/utils";
import { InputColorPicker } from "@/components/core/theme/input-color-picker";
import { SettingsHeading } from "@/components/settings/heading";
import { useWorkspace } from "@/hooks/store/use-workspace";
import useDebounce from "@/hooks/use-debounce";
import { BrandPreview } from "@/projectzero/brand/brand-preview";
import type { TGround } from "@/projectzero/brand/ground";
import { ContrastNotice } from "@/projectzero/brand/contrast-notice";
import { ImageField } from "@/projectzero/brand/image-field";
import { DEFAULT_COLOUR, readableInk } from "@/projectzero/brand/ink";
import { FillBar } from "@/projectzero/ai/fill-bar";
import type { TSide } from "@/projectzero/ai/fill";
import { useFill } from "@/projectzero/ai/use-fill";
import { LinkListEditor, isBlank, isComplete } from "@/projectzero/brand/link-list-editor";
import { brandingService } from "@/projectzero/services/branding.service";
import type { TBrandImage, TBrandSettings, TBrandTexts } from "@/projectzero/services/branding.service";
import type { TPzError } from "@/projectzero/services/pz-api.service";

const IMAGES: { key: TBrandImage; ground: TGround }[] = [
  { key: "logo_light", ground: "light" },
  { key: "logo_dark", ground: "dark" },
  { key: "favicon", ground: "light" },
];
const TEXTS = [
  "product_name",
  "primary_color",
  "support_label",
  "support_target",
  "help_links",
  "home_shortcuts",
] as const;
const isColour = (text: string) => /^#[0-9a-f]{6}$/i.test(text);
const LISTS = ["help_links", "home_shortcuts"] as const;
type TList = (typeof LISTS)[number];

type TProblems = Partial<Record<keyof TBrandTexts | TBrandImage | "name", string>>;

/** The organization's name and look, saved together, with a preview beside it. For org admins. */
export function BrandingSection({ workspace }: { workspace: IWorkspace }) {
  const { t } = useTranslation();
  // Nothing replaces what somebody is typing, also when they come back to the window.
  const { data, error, mutate } = useSWR("pz-branding", brandingService.load, {
    revalidateOnFocus: false,
    revalidateOnReconnect: false,
  });

  if (error)
    return (
      <EmptyStateCompact
        assetKey="unknown"
        title={t("pz-branding:could_not_load")}
        rootClassName="rounded-lg border border-subtle py-10"
        actions={[{ label: t("common.retry"), onClick: () => void mutate(), variant: "secondary" }]}
      />
    );
  if (!data)
    return (
      <Loader className="flex flex-col gap-4">
        <Loader.Item height="32px" width="40%" />
        <Loader.Item height="280px" width="100%" />
      </Loader>
    );
  return (
    <BrandingForm
      key={data.version}
      saved={data}
      workspace={workspace}
      onSaved={(next) => mutate(next, { revalidate: false })}
    />
  );
}

type Props = { saved: TBrandSettings; workspace: IWorkspace; onSaved: (next: TBrandSettings) => Promise<unknown> };

function BrandingForm({ saved, workspace, onSaved }: Props) {
  const { t } = useTranslation();
  const { updateWorkspace } = useWorkspace();
  const brand = useBrand();
  const [name, setName] = useState(workspace.name);
  const [texts, setTexts] = useState<TBrandTexts>(() => pick(saved, TEXTS));
  const [images, setImages] = useState<Partial<Record<TBrandImage, { file: File; url: string } | null>>>({});
  const [problems, setProblems] = useState<TProblems>({});
  const [isSaving, setIsSaving] = useState(false);
  const [wasTried, setWasTried] = useState(false);
  const [keptColour, setKeptColour] = useState<string | null>(null);

  // The browser keeps a chosen file in memory for as long as its address exists.
  const addresses = useRef<string[]>([]);
  useEffect(() => () => addresses.current.forEach((url) => URL.revokeObjectURL(url)), []);

  const isLookChanged = !isEqual(texts, pick(saved, TEXTS)) || !isEmpty(images);
  const isChanged = isLookChanged || name.trim() !== workspace.name;

  const typed = isColour(texts.primary_color) ? texts.primary_color.toUpperCase() : null;
  const asked = useDebounce(typed, 300);
  const isAsking = !!asked && asked !== saved.primary_color;
  const { data: answered } = useSWR(
    isAsking ? ["pz-brand-colours", asked] : null,
    () => brandingService.colours(asked!),
    { keepPreviousData: true, revalidateOnFocus: false }
  );
  const colours = (isAsking && answered) || saved;

  // The titles of the help links and the home shortcuts. Each row goes by its list and its place in it.
  const fill = useFill(
    LISTS.flatMap((list) =>
      texts[list].map((link, at) => ({
        key: `${list}:${at}`,
        about: "shortcut" as const,
        en: link.title_en,
        ar: link.title_ar,
        max: 80,
      }))
    ),
    (key, side, text) => {
      const [list, at] = key.split(":") as [TList, string];
      setTexts((now) => ({
        ...now,
        [list]: now[list].map((link, index) => (index === Number(at) ? { ...link, [`title_${side}`]: text } : link)),
      }));
    }
  );
  const proposedIn = (list: TList) => (index: number, side: TSide) => fill.isProposed(`${list}:${index}`, side);

  const change = (values: Partial<TBrandTexts>) => {
    setTexts({ ...texts, ...values });
    setProblems({});
  };
  const choose = (key: TBrandImage, file: File | null) => {
    const { [key]: _, ...others } = images;
    const url = file && URL.createObjectURL(file);
    if (url) addresses.current.push(url);
    // Nothing to remove when only an unsaved file was there.
    setImages(
      file && url ? { ...images, [key]: { file, url } } : saved[`${key}_url`] ? { ...images, [key]: null } : others
    );
    setProblems({});
  };
  const urlOf = (key: TBrandImage) => {
    const image = images[key];
    return image === undefined ? saved[`${key}_url`] : (image?.url ?? null);
  };

  const discard = () => {
    fill.stop();
    fill.forget();
    setName(workspace.name);
    setTexts(pick(saved, TEXTS));
    setImages({});
    setProblems({});
    setWasTried(false);
  };

  const save = async (event: FormEvent) => {
    event.preventDefault();
    const help_links = texts.help_links.filter((link) => !isBlank(link));
    const home_shortcuts = texts.home_shortcuts.filter((link) => !isBlank(link));
    const found: TProblems = {
      ...(!name.trim() && { name: t("pz-branding:needed.name") }),
      ...(!texts.product_name.trim() && { product_name: t("pz-branding:needed.product_name") }),
      ...(!typed && { primary_color: t("pz-branding:needed.primary_color") }),
    };
    setProblems(found);
    setWasTried(true);
    if (!isEmpty(found) || ![...help_links, ...home_shortcuts].every(isComplete)) return;

    setIsSaving(true);
    try {
      if (name.trim() !== workspace.name) await updateWorkspace(workspace.slug, { name: name.trim() });
      if (isLookChanged) {
        const files = Object.fromEntries(Object.entries(images).map(([key, image]) => [key, image?.file ?? null]));
        const next = await brandingService.save({ ...texts, primary_color: typed!, help_links, home_shortcuts }, files);
        await loadBrand(API_BASE_URL);
        await onSaved(next);
      }
    } catch (refusal) {
      const { message, details } = (refusal ?? {}) as Partial<TPzError>;
      const fields = Object.keys(details?.fields ?? {});
      if (details?.field) setProblems({ [details.field as TBrandImage]: message });
      else if (fields.includes("support_target"))
        setProblems({ support_target: t("pz-branding:needed.support_target") });
      else
        setToast({
          type: "error",
          title: t("pz-settings:not_saved"),
          message: message || t("pz-settings:try_again"),
        });
    } finally {
      setIsSaving(false);
    }
  };

  return (
    <form className="flex flex-col gap-8" onSubmit={(event) => void save(event)} noValidate>
      <SettingsHeading
        variant="h6"
        title={t("pz-branding:title")}
        description={t("pz-branding:about")}
        control={
          <div className="flex gap-2">
            <Button
              variant="secondary"
              size="md"
              stretch="auto"
              label={t("common.discard")}
              onClick={discard}
              disabled={!isChanged || isSaving}
            />
            <Button
              type="submit"
              variant="primary"
              size="md"
              stretch="auto"
              label={t("save")}
              disabled={!isChanged}
              loading={isSaving}
            />
          </div>
        }
        className="sticky top-0 z-10 bg-surface-1 py-2"
      />

      <div className="grid items-start gap-8 @min-[48rem]:grid-cols-2">
        <div className="flex min-w-0 flex-col gap-5">
          <InputField
            size="lg"
            orientation="vertical"
            maxLength={80}
            label={t("pz-branding:name")}
            description={t("pz-branding:name_about")}
            value={name}
            onChange={(event) => setName(event.target.value)}
            error={problems.name}
          />
          <InputField
            size="lg"
            orientation="vertical"
            maxLength={64}
            label={t("pz-branding:product_name")}
            description={t("pz-branding:product_name_about")}
            value={texts.product_name}
            onChange={(event) => change({ product_name: event.target.value })}
            error={problems.product_name}
          />
          <div className="flex flex-col gap-3">
            {IMAGES.map(({ key, ground }) => (
              <ImageField
                key={key}
                label={t(`pz-branding:${key}`)}
                ground={ground}
                url={urlOf(key)}
                onChoose={(file) => choose(key, file)}
                onRemove={() => choose(key, null)}
                error={problems[key]}
                mark={key === "favicon"}
              />
            ))}
            <p className="text-caption-md-regular text-tertiary">{t("pz-branding:image.about")}</p>
          </div>
          <div className="flex flex-col gap-2">
            <label htmlFor="primary_color" className="text-body-xs-medium text-secondary">
              {t("pz-branding:primary_color")}
            </label>
            {/* Left to right also in Arabic, or the button would cover the colour's code. */}
            <div dir="ltr">
              <InputColorPicker
                name="primary_color"
                value={texts.primary_color}
                onChange={(primary_color) => change({ primary_color })}
                placeholder={DEFAULT_COLOUR}
                hasError={!!problems.primary_color}
                style={typed ? { backgroundColor: typed, color: readableInk(typed) } : undefined}
              />
            </div>
            {problems.primary_color && (
              <p role="alert" className="text-caption-md-regular text-danger-primary">
                {problems.primary_color}
              </p>
            )}
            {typed && colours.suggested_color && keptColour !== typed && typed !== saved.primary_color && (
              <ContrastNotice
                colour={typed}
                suggestion={colours.suggested_color}
                onUse={() => change({ primary_color: colours.suggested_color! })}
                onKeep={() => setKeptColour(typed)}
              />
            )}
          </div>
          <InputField
            size="lg"
            orientation="vertical"
            dir="auto"
            maxLength={500}
            label={t("pz-branding:support_target")}
            description={t("pz-branding:support_target_about")}
            placeholder="support@example.org"
            value={texts.support_target}
            onChange={(event) => change({ support_target: event.target.value.trim() })}
            error={problems.support_target}
          />
          <InputField
            size="lg"
            orientation="vertical"
            maxLength={100}
            label={t("pz-branding:support_label")}
            description={t("pz-branding:support_label_about")}
            value={texts.support_label}
            onChange={(event) => change({ support_label: event.target.value })}
          />
        </div>
        <div className="sticky top-20 min-w-0">
          <BrandPreview
            brand={{
              ...brand,
              product_name: texts.product_name.trim() || saved.product_name,
              primary_color: typed ?? saved.primary_color,
              tokens: colours.tokens,
              logo_light_url: urlOf("logo_light"),
              logo_dark_url: urlOf("logo_dark"),
              favicon_url: urlOf("favicon"),
              support: { label: texts.support_label, target: texts.support_target },
            }}
          />
        </div>
      </div>

      <FillBar fill={fill} />
      <LinkListEditor
        title={t("pz-branding:help_links")}
        description={t("pz-branding:help_links_about")}
        links={texts.help_links}
        onChange={(help_links) => change({ help_links })}
        showsProblems={wasTried}
        proposed={proposedIn("help_links")}
      />
      <LinkListEditor
        title={t("pz-branding:home_shortcuts")}
        description={t("pz-branding:home_shortcuts_about")}
        links={texts.home_shortcuts}
        onChange={(home_shortcuts) => change({ home_shortcuts })}
        showsProblems={wasTried}
        proposed={proposedIn("home_shortcuts")}
      />
    </form>
  );
}
