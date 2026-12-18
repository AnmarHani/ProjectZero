// SPDX-License-Identifier: AGPL-3.0-only

import type { ReactNode } from "react";
import { useParams } from "react-router";
import useSWR from "swr";
import { TemplatesOutline } from "@makeplane/propel/icons";
import { useTranslation } from "@plane/i18n";
import { cn } from "@plane/utils";
import Link from "next/link";
import { dayText } from "@/orgdesk/i18n/dates";
import { Sentence } from "@/orgdesk/i18n/sentence";
import { templateService } from "@/orgdesk/services/template.service";
import type { TTemplateKind } from "@/orgdesk/services/template.service";

const ASKED = { work_item: "work_items", cycle: "cycles", project: "projects" } as const;

/** The SWR key of the line, so that what makes or saves work can read it again. */
export const madeFromKey = (kind: TTemplateKind, id: string) => ["od-made-from", kind, id];

type Props = { kind: TTemplateKind; id: string; className?: string };

/**
 * "Made from the template Onboarding, version 3, by Sara Haddad on 17 Dec." at the foot of what a template made
 * (FR-24.57). The name is a link for whoever may see the template; for others the line names no template. Work that
 * was not made from one has no line.
 */
export function OrgdeskMadeFrom({ kind, id, className }: Props) {
  const { workspaceSlug = "" } = useParams();
  const { t, currentLocale } = useTranslation();
  const { data } = useSWR(id ? madeFromKey(kind, id) : null, () => templateService.madeFrom({ [ASKED[kind]]: [id] }), {
    revalidateOnFocus: false,
    shouldRetryOnError: false,
  });
  const made = data?.made[id];
  if (!made) return null;
  // A person who was removed from the workspace for good is no longer named.
  const person = made.by?.display_name || t("od-templates:made_from.someone");
  const values = { date: dayText(made.at, currentLocale), n: made.version };
  let text: string;
  let parts: Record<string, ReactNode> = { person };
  if (made.template) {
    // Made from the draft by someone who may change the template, to try it.
    text = made.version === null ? "od-templates:made_from.named_draft" : "od-templates:made_from.named";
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
  } else text = "od-templates:made_from.unnamed";
  return (
    <p className={cn("flex items-start gap-2 text-caption-md-regular text-placeholder", className)}>
      <TemplatesOutline className="mt-0.5 size-3.5 shrink-0" aria-hidden="true" />
      <span>
        <Sentence id={text} values={values} parts={parts} />
      </span>
    </p>
  );
}
