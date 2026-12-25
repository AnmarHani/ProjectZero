// Copyright (c) 2023-present Plane Software, Inc. and contributors
// SPDX-License-Identifier: AGPL-3.0-only
// See the LICENSE file for details.

import { useState } from "react";
import Link from "next/link";
import { AutomationsOutline } from "@makeplane/propel/icons";
import { Row } from "@plane/blocks/layout";
import { useTranslation } from "@plane/i18n";
import { ListGroup } from "@/projectzero/components/list-group";
import { dayText } from "@/projectzero/i18n/dates";
import type { Question } from "../model";

/** The open questions of automations, below the requests that wait for a decision. */
export function QuestionsGroup({ workspaceSlug, questions }: { workspaceSlug: string; questions: Question[] }) {
  const { t, currentLocale } = useTranslation();
  const [isFolded, setIsFolded] = useState(false);
  const name = t("pz-flow:question.group");
  return (
    <ListGroup
      name={name}
      heading={
        <>
          <AutomationsOutline aria-hidden="true" className="size-4 text-tertiary" />
          <span className="truncate text-body-sm-medium text-primary">{name}</span>
          <span className="text-body-xs-medium text-tertiary">{questions.length}</span>
        </>
      }
      isExpanded={!isFolded}
      onToggle={() => setIsFolded(!isFolded)}
    >
      {questions.map(({ id, title, by, due_at: until }) => (
        <Row key={id} className="border-b border-subtle hover:bg-layer-transparent-hover">
          <Link
            href={`/${workspaceSlug}/approvals/${id}/`}
            className="flex min-h-11 items-center gap-x-4 rounded-sm focus-visible:outline-2 focus-visible:outline-accent-strong max-md:flex-wrap max-md:content-center max-md:py-2"
          >
            <bdi className="min-w-0 flex-1 truncate text-body-sm-medium text-primary max-md:basis-full">{title}</bdi>
            <bdi className="truncate text-body-xs-regular text-secondary">{by.display_name}</bdi>
            {until && (
              <span className="shrink-0 text-body-xs-regular text-tertiary">
                {t("pz-flow:question.until", { date: dayText(until, currentLocale) })}
              </span>
            )}
          </Link>
        </Row>
      ))}
    </ListGroup>
  );
}
