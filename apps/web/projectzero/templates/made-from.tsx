// SPDX-License-Identifier: AGPL-3.0-only

import type { ReactNode } from "react";
import { useParams } from "react-router";
import useSWR from "swr";
import { TemplatesOutline } from "@makeplane/propel/icons";
import { useTranslation } from "@plane/i18n";
import { cn } from "@plane/utils";
import Link from "next/link";
import { dayText } from "@/projectzero/i18n/dates";
import { Sentence } from "@/projectzero/i18n/sentence";
import { useUser } from "@/hooks/store/user";
import { useProjectZero } from "@/projectzero/store/use-projectzero";
import type { TTemplateKind } from "@/projectzero/services/template.service";

/** The SWR key of the line, so that what makes or saves work can read it again. */
export const madeFromKey = (kind: TTemplateKind, id: string) => ["pz-made-from", kind, id];

type Props = { kind: TTemplateKind; id: string; className?: string };

/**
 * "Made from the template Onboarding, version 3, by Sara Haddad on 17 Dec." at the foot of what a template made
 *. The name is a link for whoever may see the template; for others the line names no template. Work that
 * was not made from one has no line.
 */
export function ProjectZeroMadeFromLine({ kind, id, className }: Props) {
  const { workspaceSlug = "" } = useParams();
  const { t, currentLocale } = useTranslation();
  const { data: me } = useUser();
  const { madeFrom } = useProjectZero();
  const { data: made } = useSWR(
    me?.id && id ? [...madeFromKey(kind, id), me.id, currentLocale] : null,
    () => madeFrom.read(kind, id),
    {
      shouldRetryOnError: false,
    }
  );
  if (!made) return null;
  // A person who was removed from the workspace for good is no longer named.
  const person = made.by?.display_name || t("pz-templates:made_from.someone");
  const values = { date: dayText(made.at, currentLocale), n: made.version };
  let text: string;
  let parts: Record<string, ReactNode> = { person };
  if (made.template) {
    // Made from the draft by someone who may change the template, to try it.
    text = made.version === null ? "pz-templates:made_from.named_draft" : "pz-templates:made_from.named";
    parts = {
      ...parts,
      name: (
        <Link
          href={`/${workspaceSlug}/templates/${made.template.id}`}
          className="text-secondary underline-offset-2 hover:underline"
        >
          {made.template.label}
        </Link>
      ),
    };
  } else text = "pz-templates:made_from.unnamed";
  return (
    <p className={cn("flex items-start gap-2 text-caption-md-regular text-placeholder", className)}>
      <TemplatesOutline className="mt-0.5 size-3.5 shrink-0" aria-hidden="true" />
      <span>
        <Sentence id={text} values={values} parts={parts} />
      </span>
    </p>
  );
}

export const ProjectZeroMadeFrom = ProjectZeroMadeFromLine;
