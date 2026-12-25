// SPDX-License-Identifier: AGPL-3.0-only

import { useEffect, useState } from "react";
import type { ComponentProps, FormEvent } from "react";
import { observer } from "mobx-react";
import Link from "next/link";
import { useDropzone } from "react-dropzone";
import { Banner } from "@makeplane/propel/components/banner";
import { Button } from "@makeplane/propel/components/button";
import { CheckboxField } from "@makeplane/propel/components/checkbox-field";
import { Icon } from "@makeplane/propel/components/icon";
import { IconButton } from "@makeplane/propel/components/icon-button";
import { TextAreaField } from "@makeplane/propel/components/text-area-field";
import { CloseOutline, TickCircleFilled } from "@makeplane/propel/icons";
import { ACCEPTED_AVATAR_IMAGE_MIME_TYPES_FOR_REACT_DROPZONE } from "@plane/constants";
import { useTranslation } from "@plane/i18n";
import { cn, useBrand } from "@plane/utils";
import { useInstance } from "@/hooks/store/use-instance";
import { helpService } from "@/projectzero/services/help.service";
import type { TPzError } from "@/projectzero/services/pz-api.service";
import { useAccess } from "@/projectzero/store/use-access";

/** The proxy takes 5 MB for the whole message. */
const MOST_BYTES = 4 * 1024 * 1024;

/** A message in the person's own mail program, for when this server cannot send it. */
export const mailTo = (address: string, subject: string, body: string) =>
  `mailto:${address}?subject=${encodeURIComponent(subject)}&body=${encodeURIComponent(body)}`;

const OutsideLink = ({ children, ...props }: ComponentProps<"a">) => <a {...props}>{children}</a>;

type Props = { slug: string; pathname: string; onDone: () => void };

/** What happened, on which page, and a picture if one helps. It goes to the address in the organization settings. */
export const SupportForm = observer(function SupportForm({ slug, pathname, onDone }: Props) {
  const { t } = useTranslation();
  const { product_name, support } = useBrand();
  const { config } = useInstance();
  const { can } = useAccess();
  const [text, setText] = useState("");
  const [isPageIncluded, setIsPageIncluded] = useState(true);
  const [picture, setPicture] = useState<{ file: File; url: string } | null>(null);
  const [pictureProblem, setPictureProblem] = useState("");
  const [problem, setProblem] = useState("");
  const [state, setState] = useState<"writing" | "sending" | "sent">("writing");
  const { target } = support;

  // The browser keeps the picture in memory for as long as its address exists.
  useEffect(() => () => void (picture && URL.revokeObjectURL(picture.url)), [picture]);

  const take = (file: File) => {
    setPicture({ file, url: URL.createObjectURL(file) });
    setPictureProblem("");
  };
  const { getRootProps, getInputProps, open, isDragActive } = useDropzone({
    accept: ACCEPTED_AVATAR_IMAGE_MIME_TYPES_FOR_REACT_DROPZONE,
    maxSize: MOST_BYTES,
    multiple: false,
    noClick: true,
    noKeyboard: true,
    onDropAccepted: ([file]) => take(file),
    onDropRejected: () => setPictureProblem(t("pz-help:support.picture_refused")),
  });

  if (!target)
    return (
      <div className="flex flex-col items-start gap-3">
        <p className="text-body-sm-regular text-secondary">
          {t(can("org.settings.manage") ? "pz-help:support.none_admin" : "pz-help:support.none")}
        </p>
        {can("org.settings.manage") && (
          <Button
            variant="primary"
            size="lg"
            stretch="auto"
            label={t("pz-help:support.set")}
            onClick={onDone}
            nativeButton={false}
            render={<Link href={`/${slug}/settings/`} />}
          />
        )}
      </div>
    );
  if (target.startsWith("https://"))
    return (
      <div className="flex flex-col items-start gap-3">
        <p className="text-body-sm-regular text-secondary">{t("pz-help:support.page_about")}</p>
        <Button
          variant="primary"
          size="lg"
          stretch="auto"
          label={support.label || t("pz-help:support.open")}
          nativeButton={false}
          render={<OutsideLink href={target} target="_blank" rel="noreferrer" />}
        />
      </div>
    );
  if (state === "sent")
    return (
      <div role="status" className="flex flex-col items-start gap-3">
        <TickCircleFilled className="pz-arrive size-10 text-success-primary" aria-hidden="true" />
        <p className="text-body-md-semibold text-primary">{t("pz-help:support.sent")}</p>
        <p className="text-body-sm-regular text-secondary">{t("pz-help:support.sent_about")}</p>
        <Button variant="secondary" size="lg" stretch="auto" label={t("pz-help:support.done")} onClick={onDone} />
      </div>
    );

  const page = isPageIncluded ? pathname : undefined;
  const ownMail = mailTo(
    target,
    t("pz-help:support.subject", { product: product_name }),
    page ? `${text}\n\n${window.location.origin}${page}` : text
  );
  const sends = !!config?.is_smtp_configured;

  const send = async (event: FormEvent) => {
    event.preventDefault();
    if (!text.trim() || state === "sending") return;
    setState("sending");
    setProblem("");
    try {
      await helpService.write({ text: text.trim(), page, picture: picture?.file });
      setState("sent");
    } catch (error) {
      setProblem((error as TPzError).message || t("pz-help:support.no_answer"));
      setState("writing");
    }
  };

  return (
    <form onSubmit={(event) => void send(event)} className="flex flex-col gap-5">
      <p className="text-body-sm-regular text-secondary">
        {t("pz-help:support.about", { name: support.label || target })}
      </p>
      <TextAreaField
        size="lg"
        rows={6}
        dir={text ? "auto" : undefined}
        maxLength={5000}
        label={t("pz-help:support.text")}
        placeholder={t("pz-help:support.example")}
        value={text}
        onChange={(event) => setText(event.target.value)}
        onPaste={(event) => {
          const file = [...event.clipboardData.files].find(({ type }) => type.startsWith("image/"));
          if (!file || !sends) return;
          event.preventDefault();
          if (file.size > MOST_BYTES) setPictureProblem(t("pz-help:support.picture_refused"));
          else take(file);
        }}
      />
      {sends && (
        <div
          {...getRootProps({
            className: cn("flex flex-col items-start gap-2 rounded-lg border border-dashed border-strong p-3", {
              "border-accent-strong bg-accent-subtle": isDragActive,
            }),
          })}
        >
          <input {...getInputProps({ "aria-label": t("pz-help:support.picture") })} />
          {picture ? (
            <div className="relative">
              <img src={picture.url} alt={t("pz-help:support.picture")} className="max-h-40 rounded-md" />
              <span className="absolute end-1.5 top-1.5 rounded-md bg-surface-1">
                <IconButton
                  variant="secondary"
                  size="sm"
                  icon={<Icon icon={CloseOutline} />}
                  aria-label={t("pz-help:support.remove_picture")}
                  onClick={() => setPicture(null)}
                />
              </span>
            </div>
          ) : (
            <Button
              variant="secondary"
              size="md"
              stretch="auto"
              label={t("pz-help:support.add_picture")}
              onClick={open}
            />
          )}
          <p
            role={pictureProblem ? "alert" : undefined}
            className={cn("text-caption-md-regular text-tertiary", { "text-danger-primary": pictureProblem })}
          >
            {pictureProblem || t("pz-help:support.picture_about")}
          </p>
        </div>
      )}
      <CheckboxField
        size="md"
        label={t("pz-help:support.include_page")}
        description={pathname}
        checked={isPageIncluded}
        onCheckedChange={setIsPageIncluded}
      />
      {problem && <Banner role="alert" variant="danger" placement="inline" title={problem} />}
      <div className="flex flex-wrap items-center gap-3">
        {sends && (
          <Button
            type="submit"
            variant="primary"
            size="lg"
            stretch="auto"
            label={t("pz-help:support.send")}
            loading={state === "sending"}
            disabled={!text.trim()}
          />
        )}
        {(!sends || problem) && (
          <Button
            variant={sends ? "secondary" : "primary"}
            size="lg"
            stretch="auto"
            label={t("pz-help:support.own_mail")}
            nativeButton={false}
            render={<OutsideLink href={ownMail} />}
          />
        )}
      </div>
    </form>
  );
});
