// SPDX-License-Identifier: AGPL-3.0-only

import { useState } from "react";
import { Button } from "@makeplane/propel/components/button";
import { setToast } from "@plane/blocks/toast";
import { useTranslation } from "@plane/i18n";
import { LinkListEditor, isBlank, isComplete } from "@/projectzero/brand/link-list-editor";
import type { TLink } from "@/projectzero/services/branding.service";
import type { TPzError } from "@/projectzero/services/pz-api.service";
import { requestTypeService } from "@/projectzero/services/request-type.service";
import type { TBuilderTabProps } from "./tabs";

/** As many as the server keeps for a type. */
const MOST = 8;

const sameLinks = (one: TLink[], other: TLink[]) =>
  one.length === other.length &&
  one.every(
    (link, at) =>
      link.title_en === other[at].title_en && link.title_ar === other[at].title_ar && link.url === other[at].url
  );

/**
 * Articles that may answer the question before anybody asks. They show above the form and are no part of a
 * version, so "Save links" applies them at once.
 */
export function HelpLinksTab({ type, run, readOnly }: TBuilderTabProps) {
  const { t } = useTranslation();
  const [links, setLinks] = useState<TLink[]>(() => (type.help_links.length ? type.help_links : []));
  const [wasTried, setWasTried] = useState(false);
  const [isSaving, setIsSaving] = useState(false);
  const kept = links.filter((link) => !isBlank(link));
  const isChanged = !sameLinks(kept, type.help_links);

  const save = async () => {
    setWasTried(true);
    if (!kept.every(isComplete)) return;
    setIsSaving(true);
    try {
      await run(() => requestTypeService.update(type.id, { help_links: kept }));
      setLinks(kept);
      setWasTried(false);
      setToast({ type: "success", title: t("pz-request-types:help_links.saved") });
    } catch (refusal) {
      setToast({
        type: "error",
        title: t("pz-request-types:help_links.not_saved"),
        message: (refusal as TPzError).message || t("pz-common:try_again"),
      });
    } finally {
      setIsSaving(false);
    }
  };

  if (readOnly) return <ReadOnlyLinks links={type.help_links} />;

  return (
    <form
      className="@container flex max-w-3xl flex-col gap-6"
      onSubmit={(event) => {
        event.preventDefault();
        void save();
      }}
    >
      <LinkListEditor
        title={t("pz-request-types:help_links.title")}
        description={t("pz-request-types:help_links.about")}
        links={links}
        onChange={setLinks}
        showsProblems={wasTried}
        most={MOST}
        isOrdered
      />
      <div>
        <Button
          type="submit"
          variant="primary"
          size="md"
          stretch="auto"
          label={t("pz-request-types:help_links.save")}
          loading={isSaving}
          disabled={isSaving || !isChanged}
        />
      </div>
    </form>
  );
}

/** Below 768 px the builder only shows what is there. */
function ReadOnlyLinks({ links }: { links: TLink[] }) {
  const { t } = useTranslation();
  if (links.length === 0)
    return <p className="text-body-sm-regular text-tertiary">{t("pz-request-types:help_links.none")}</p>;
  return (
    <ul className="flex max-w-3xl flex-col gap-2">
      {links.map((link) => (
        <li key={link.url} className="flex min-w-0 flex-col">
          <span dir="auto" className="text-body-sm-medium text-primary">
            {link.title_en || link.title_ar}
          </span>
          <span dir="ltr" className="truncate text-start text-body-xs-regular text-tertiary">
            {link.url}
          </span>
        </li>
      ))}
    </ul>
  );
}
