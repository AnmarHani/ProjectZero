// SPDX-License-Identifier: AGPL-3.0-only

import { useEffect, useRef, useState } from "react";
import { isEmpty, pick } from "lodash-es";
import { observer } from "mobx-react";
import useSWR from "swr";
import { InputField } from "@makeplane/propel/components/input-field";
import { API_BASE_URL } from "@plane/constants";
import { useTranslation } from "@plane/i18n";
import { cn, loadBrand, useBrand } from "@plane/utils";
import { InputColorPicker } from "@/components/core/theme/input-color-picker";
import { useWorkspace } from "@/hooks/store/use-workspace";
import useDebounce from "@/hooks/use-debounce";
import { BrandPreview } from "@/projectzero/brand/brand-preview";
import { ContrastNotice } from "@/projectzero/brand/contrast-notice";
import { ImageField } from "@/projectzero/brand/image-field";
import { DEFAULT_COLOUR, readableInk } from "@/projectzero/brand/ink";
import { CouldNotLoad } from "@/projectzero/components/could-not-load";
import { brandingService } from "@/projectzero/services/branding.service";
import type { TBrandSettings } from "@/projectzero/services/branding.service";
import type { TPzError } from "@/projectzero/services/pz-api.service";
import { StepFrame } from "../guide/step-frame";
import type { TStepProps } from "../guide/step-frame";
import { StepLoader } from "../guide/step-loader";

const TEXTS = [
  "product_name",
  "primary_color",
  "support_label",
  "support_target",
  "help_links",
  "home_shortcuts",
] as const;
/** To start with. Any other colour can be typed or picked. */
const COLOURS = [DEFAULT_COLOUR, "#1D4ED8", "#6D28D9", "#B4235A", "#C2410C", "#3F6212", "#334155"];
const isColour = (text: string) => /^#[0-9a-f]{6}$/i.test(text);

export function LookStep({ nav }: TStepProps) {
  const { data, error, mutate } = useSWR("pz-branding", brandingService.load, { revalidateOnFocus: false });
  const { t } = useTranslation();
  if (error && !data) return <CouldNotLoad title={t("pz-branding:could_not_load")} retry={mutate} />;
  if (!data) return <StepLoader />;
  return <LookForm key={data.version} nav={nav} saved={data} onSaved={(next) => mutate(next, { revalidate: false })} />;
}

type Props = { nav: TStepProps["nav"]; saved: TBrandSettings; onSaved: (next: TBrandSettings) => Promise<unknown> };

const LookForm = observer(function LookForm({ nav, saved, onSaved }: Props) {
  const { t } = useTranslation();
  const brand = useBrand();
  const { currentWorkspace, updateWorkspace } = useWorkspace();
  const [name, setName] = useState(currentWorkspace?.name ?? "");
  const [colour, setColour] = useState(saved.primary_color);
  const [logo, setLogo] = useState<{ file: File; url: string } | null>();
  const [keptColour, setKeptColour] = useState("");
  const [problems, setProblems] = useState<{ name?: string; colour?: string; logo?: string }>({});

  // The browser keeps a chosen file in memory for as long as its address exists.
  const addresses = useRef<string[]>([]);
  useEffect(() => () => addresses.current.forEach((url) => URL.revokeObjectURL(url)), []);

  const typed = isColour(colour) ? colour.toUpperCase() : null;
  const asked = useDebounce(typed, 200);
  const isAsking = !!asked && asked !== saved.primary_color;
  const { data: answered } = useSWR(
    isAsking ? ["pz-brand-colours", asked] : null,
    () => brandingService.colours(asked!),
    { keepPreviousData: true, revalidateOnFocus: false }
  );
  const colours = (isAsking && answered) || saved;
  const logoUrl = logo === undefined ? saved.logo_light_url : (logo?.url ?? null);

  const save = async () => {
    const found = {
      ...(!name.trim() && { name: t("pz-branding:needed.name") }),
      ...(!typed && { colour: t("pz-branding:needed.primary_color") }),
    };
    setProblems(found);
    if (!isEmpty(found) || !currentWorkspace) return false;
    if (name.trim() !== currentWorkspace.name) await updateWorkspace(currentWorkspace.slug, { name: name.trim() });
    if (typed === saved.primary_color && logo === undefined) return true;
    try {
      const files = logo === undefined ? {} : { logo_light: logo?.file ?? null };
      const next = await brandingService.save({ ...pick(saved, TEXTS), primary_color: typed! }, files);
      await loadBrand(API_BASE_URL);
      await onSaved(next);
    } catch (error) {
      const { details, message } = error as TPzError;
      if (!details?.field) throw error;
      setProblems({ logo: message });
      return false;
    }
    return true;
  };

  return (
    <StepFrame
      nav={nav}
      title={t("pz-setup:steps.look.title")}
      about={t("pz-setup:steps.look.about")}
      onContinue={save}
      stage={
        <BrandPreview
          brand={{
            ...brand,
            primary_color: typed ?? saved.primary_color,
            tokens: colours.tokens,
            logo_light_url: logoUrl,
            logo_dark_url: saved.logo_dark_url ?? logoUrl,
          }}
        />
      }
    >
      <InputField
        size="xl"
        orientation="vertical"
        maxLength={80}
        label={t("pz-branding:name")}
        value={name}
        onChange={(event) => {
          setName(event.target.value);
          setProblems({});
        }}
        error={problems.name}
      />
      <ImageField
        label={t("pz-setup:steps.look.logo")}
        ground="light"
        url={logoUrl}
        onChoose={(file) => {
          const url = URL.createObjectURL(file);
          addresses.current.push(url);
          setLogo({ file, url });
          setProblems({});
        }}
        onRemove={() => setLogo(saved.logo_light_url ? null : undefined)}
        error={problems.logo}
      />
      <div className="flex flex-col gap-3">
        <label htmlFor="setup-colour" className="text-body-xs-medium text-secondary">
          {t("pz-branding:primary_color")}
        </label>
        <div role="group" aria-label={t("pz-setup:steps.look.colours")} className="flex flex-wrap gap-2.5">
          {COLOURS.map((one) => (
            <button
              key={one}
              type="button"
              aria-label={one}
              aria-pressed={typed === one.toUpperCase()}
              onClick={() => {
                setColour(one);
                setProblems({});
              }}
              style={{ backgroundColor: one }}
              className={cn(
                "ring-offset-surface-1 size-9 rounded-full ring-offset-2 transition-transform hover:scale-110",
                {
                  "ring-2 ring-accent-strong": typed === one.toUpperCase(),
                }
              )}
            />
          ))}
        </div>
        {/* Left to right also in Arabic, or the button would cover the colour's code. */}
        <div dir="ltr">
          <InputColorPicker
            name="setup-colour"
            value={colour}
            onChange={(next) => {
              setColour(next);
              setProblems({});
            }}
            placeholder={DEFAULT_COLOUR}
            hasError={!!problems.colour}
            style={typed ? { backgroundColor: typed, color: readableInk(typed) } : undefined}
          />
        </div>
        {problems.colour && (
          <p role="alert" className="text-caption-md-regular text-danger-primary">
            {problems.colour}
          </p>
        )}
        {typed && colours.suggested_color && keptColour !== typed && typed !== saved.primary_color && (
          <ContrastNotice
            colour={typed}
            suggestion={colours.suggested_color}
            onUse={() => setColour(colours.suggested_color!)}
            onKeep={() => setKeptColour(typed)}
          />
        )}
      </div>
    </StepFrame>
  );
});
