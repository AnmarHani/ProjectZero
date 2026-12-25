// SPDX-License-Identifier: AGPL-3.0-only

import type { ReactNode } from "react";
import {
  AttachOutline,
  CloseOutline,
  EditOutline,
  GroupOutline,
  LinkOutline,
  MigrateOutline,
  PriorityOutline,
  RedoOutline,
  SendOutline,
  StateOutline,
  TickOutline,
  UndoOutline,
  UserMinusOutline,
  UserPlusOutline,
} from "@makeplane/propel/icons";
import { ActivityTimelineItem, ActivityTimelineTimestamp } from "@plane/blocks/activity";
import { useTranslation } from "@plane/i18n";
import { calculateTimeAgo } from "@plane/utils";
import { listOf } from "@/projectzero/components/personal-tasks/schedule";
import { dateAndTime } from "@/projectzero/i18n/dates";
import { isolated, label } from "@/projectzero/i18n/label";
import type { TName } from "@/projectzero/services/me.service";
import { requestFileHref } from "@/projectzero/services/request-file.service";
import type { TActivity } from "../types";

const ICONS: Record<TActivity["kind"], ReactNode> = {
  sent: <SendOutline />,
  sent_again: <SendOutline />,
  step_started: <StateOutline />,
  decided: <TickOutline />,
  answers_changed: <EditOutline />,
  handed_over: <MigrateOutline />,
  opened: <StateOutline />,
  taken: <UserPlusOutline />,
  assigned: <UserPlusOutline />,
  released: <UserMinusOutline />,
  team: <GroupOutline />,
  priority: <PriorityOutline />,
  status: <StateOutline />,
  resolved: <TickOutline />,
  closed: <TickOutline />,
  cancelled: <CloseOutline />,
  reopened: <RedoOutline />,
  shared: <GroupOutline />,
  unshared: <GroupOutline />,
  file_added: <AttachOutline />,
  task_linked: <LinkOutline />,
  task_unlinked: <LinkOutline />,
};
const DECISION_ICONS = { approve: <TickOutline />, reject: <CloseOutline />, send_back: <UndoOutline /> };

/** These say what is true from then on, so nobody stands before them. */
const WITHOUT_ACTOR = new Set<TActivity["kind"]>(["step_started", "handed_over", "opened"]);

type Props = { requestId: string; line: TActivity; isLast: boolean };

/** One thing that happened to a request, as Plane shows the activity of a work item. */
export function ActivityLine({ requestId, line, isLast }: Props) {
  const { t, currentLocale } = useTranslation();
  const nameOf = (person: { display_name: string } | null | undefined) =>
    isolated(person?.display_name ?? t("pz-request-activity:former_member"));
  const called = (name: TName) => isolated(label(name, currentLocale));

  const actor = () => {
    if (WITHOUT_ACTOR.has(line.kind)) return null;
    // The rules of the department also close a request.
    if (!line.by) return t("pz-request-activity:system");
    if ((line.kind === "sent" || line.kind === "decided") && line.for)
      return t("pz-request-activity:by_for", { name: nameOf(line.by), other: nameOf(line.for) });
    return isolated(line.by.display_name);
  };

  const text = (): string => {
    const say = (key: string, values: Record<string, unknown> = {}) => t(`pz-request-activity:${key}`, values);
    switch (line.kind) {
      case "step_started":
        return say("step_started", { number: line.step.number, step: called(line.step.name) });
      case "decided": {
        const made = say(line.decision, { number: line.step.number, step: called(line.step.name) });
        if (!line.also_for?.length) return made;
        return say("also_for", { made, names: listOf(line.also_for.map(nameOf), currentLocale) });
      }
      case "handed_over": {
        const names = listOf(line.to.map(nameOf), currentLocale);
        const step = { number: line.step.number, step: called(line.step.name) };
        return names ? say("handed_over_to", { ...step, names }) : say("handed_over", step);
      }
      case "answers_changed": {
        const names = line.questions.map((question) => (question ? called(question) : isolated(t("title"))));
        return say("answers_changed", { names: listOf(names, currentLocale) });
      }
      case "assigned":
        return say("assigned", { name: nameOf(line.who) });
      case "released":
        return line.who?.id === line.by?.id ? say("released") : say("taken_from", { name: nameOf(line.who) });
      case "team":
        return line.team ? say("team", { team: called(line.team) }) : say("no_team");
      case "priority":
        return say("priority", { priority: isolated(t(line.priority ?? "none")) });
      case "status":
        return line.status ? say("status_to", { status: called(line.status) }) : say("status");
      case "file_added":
        return say("file_added");
      default:
        return say(line.kind);
    }
  };

  const quote = line.kind === "decided" ? line.comment : line.kind === "shared" ? line.reason : undefined;
  return (
    <li>
      <ActivityTimelineItem
        icon={line.kind === "decided" ? DECISION_ICONS[line.decision] : ICONS[line.kind]}
        actor={actor()}
        timestamp={
          <>
            <ActivityTimelineTimestamp tooltip={dateAndTime(line.at)}>
              {calculateTimeAgo(line.at)}
            </ActivityTimelineTimestamp>
            {quote && (
              <blockquote className="mt-1 border-s-2 border-subtle-1 ps-2 whitespace-pre-wrap text-secondary">
                {quote}
              </blockquote>
            )}
          </>
        }
        showConnector={!isLast}
      >
        {text()}
        {line.kind === "file_added" && (
          <>
            {" "}
            <a
              href={requestFileHref(requestId, line.file.id)}
              download={line.file.name}
              className="break-words text-link-primary hover:text-link-primary-hover"
            >
              <bdi>{line.file.name}</bdi>
            </a>
          </>
        )}
      </ActivityTimelineItem>
    </li>
  );
}
