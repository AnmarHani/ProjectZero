// SPDX-License-Identifier: AGPL-3.0-only

import type { ReactNode } from "react";
import { sortBy } from "lodash-es";
import { observer } from "mobx-react";
import { Avatar } from "@makeplane/propel/components/avatar";
import {
  CreatedAtOutline,
  DueDateOutline,
  LabelsOutline,
  MembersOutline,
  PriorityOutline,
  StartDateOutline,
  StateOutline,
  UserOutline,
  WorkItemsOutline,
} from "@makeplane/propel/icons";
import {
  ActivityCommentCard,
  ActivityCommentHeader,
  ActivityTimelineItem,
  ActivityTimelineTimestamp,
} from "@plane/blocks/activity";
import { PriorityIcon, StateGroupIcon } from "@plane/blocks/icons";
import { useTranslation } from "@plane/i18n";
import type { IIssueActivity } from "@plane/types";
import {
  calculateTimeAgo,
  convertBytesToSize,
  getFileExtension,
  getFileURL,
  isEmptyHtmlString,
  renderFormattedDate,
} from "@plane/utils";
import { SidebarPropertyListItem } from "@/components/common/layout/sidebar/property-list-item";
import { ActivityIcon, ActivityMessage } from "@/components/core/activity";
import { LiteTextEditor } from "@/components/editor/lite-text";
import { RichTextEditor } from "@/components/editor/rich-text";
import { getFileIcon } from "@/components/icons";
import { useMember } from "@/hooks/store/use-member";
import { useWorkspace } from "@/hooks/store/use-workspace";
import { dateAndTime } from "@/projectzero/i18n/dates";
import { labelName, stateName } from "@/projectzero/i18n/state-name";
import type { TReadOnlyItem } from "@/projectzero/services/emergency.service";
import { API_BASE_URL } from "@plane/constants";
import { pictureAddress } from "./picture";
import { ItemFields, ItemMeeting } from "./item-parts";

type Props = { item: TReadOnlyItem };

/** One item laid out as on Plane's item page, with nothing that changes it and no way into its project. */
export function ReadOnlyItem({ item }: Props) {
  const { t } = useTranslation();
  const editor = useEditorPlace();
  const description = withPictures(item.pz.number, item.description_html ?? "", t("pz-emergency:picture"));
  return (
    <div
      role="region"
      aria-label={item.name}
      tabIndex={0}
      className="h-full overflow-y-auto focus-visible:ring-2 focus-visible:ring-accent-strong focus-visible:ring-inset"
    >
      <div className="min-h-full md:grid md:grid-cols-[minmax(0,1fr)_20rem] md:grid-rows-[auto_1fr]">
        <div className="flex flex-col gap-6 px-5 py-6 md:px-8">
          <h1 className="text-h3-semibold break-words text-primary" dir="auto">
            {item.name}
          </h1>
          {isEmptyHtmlString(description, ["img", "image-component"]) ? (
            <p className="text-body-sm-regular text-tertiary">{t("pz-emergency:no_description")}</p>
          ) : (
            <RichTextEditor
              key={description} // the editor keeps the text it starts with
              editable={false}
              id={item.id}
              initialValue={description}
              containerClassName="border-none p-0!"
              editorClassName="ps-0"
              {...editor}
            />
          )}
          {item.issue_attachments.length > 0 && (
            <Section title={t("common.attachments")}>
              <ul className="grid grid-cols-1 gap-2 lg:grid-cols-2">
                {item.issue_attachments.map(({ id, attributes, asset_url }) => (
                  <li key={id}>
                    <a
                      href={asset_url}
                      download={attributes.name}
                      className="flex h-15 items-center gap-3 rounded-lg border border-subtle-1 px-4 py-2 hover:bg-layer-1"
                    >
                      {getFileIcon(getFileExtension(attributes.name), 28)}
                      <span className="flex min-w-0 flex-col">
                        <bdi className="truncate text-body-xs-medium text-primary">{attributes.name}</bdi>
                        <bdi className="text-caption-sm-regular text-tertiary">
                          {convertBytesToSize(attributes.size)}
                        </bdi>
                      </span>
                    </a>
                  </li>
                ))}
              </ul>
            </Section>
          )}
        </div>
        <Properties item={item} />
        <div className="px-5 py-6 md:px-8">
          <Section title={t("common.activity")}>
            <History item={item} />
          </Section>
        </div>
      </div>
    </div>
  );
}

const Section = ({ title, children }: { title: string; children: ReactNode }) => (
  <section className="flex flex-col gap-4">
    <h2 className="text-body-sm-semibold text-primary">{title}</h2>
    {children}
  </section>
);

const useEditorPlace = () => {
  const { currentWorkspace } = useWorkspace();
  return { workspaceId: currentWorkspace?.id ?? "", workspaceSlug: currentWorkspace?.slug ?? "" };
};

/** Template contents are inert, so an untrusted src never loads before we replace it. */
const withPictures = (number: string, html: string, text: string) => {
  const page = document.createElement("template");
  page.innerHTML = html;
  for (const picture of page.content.querySelectorAll("image-component, img")) {
    const url = pictureAddress(number, picture.getAttribute("src") ?? "", API_BASE_URL || window.location.origin);
    picture.removeAttribute("srcset");
    if (url) {
      picture.setAttribute("src", url);
    } else {
      picture.replaceWith(document.createTextNode(text));
    }
  }
  return page.innerHTML;
};

const marked = (icon: ReactNode, text: string) => (
  <span key={text} className="flex min-w-0 items-center gap-1.5">
    {icon}
    <bdi className="min-w-0 break-words">{text}</bdi>
  </span>
);

const Properties = observer(function Properties({ item }: Props) {
  const { t } = useTranslation();
  const { getUserDetails } = useMember();
  const { state, labels, assignees, priority, start_date, target_date } = item;
  const creator = item.created_by && getUserDetails(item.created_by)?.display_name;

  const row = (Icon: typeof StateOutline, label: string, value: ReactNode) => (
    <SidebarPropertyListItem icon={Icon} label={label}>
      <span className="flex min-w-0 flex-wrap items-center gap-x-3 gap-y-1 text-body-xs-regular text-primary">
        {value || <span className="text-tertiary">{t("common.none")}</span>}
      </span>
    </SidebarPropertyListItem>
  );

  return (
    <aside
      aria-label={t("common.properties")}
      className="border-y border-subtle px-5 py-6 md:col-start-2 md:row-span-2 md:row-start-1 md:border-y-0 md:border-s md:px-6"
    >
      <h2 className="mb-5 text-body-sm-semibold text-primary">{t("common.properties")}</h2>
      <div className="flex flex-col gap-2">
        {row(
          StateOutline,
          t("common.state"),
          state && marked(<StateGroupIcon stateGroup={state.group} color={state.color} />, stateName(state))
        )}
        {row(
          PriorityOutline,
          t("common.priority"),
          priority && priority !== "none" && marked(<PriorityIcon priority={priority} />, t(priority))
        )}
        {row(
          MembersOutline,
          t("common.assignees"),
          assignees.length > 0 &&
            assignees.map(({ avatar_url, display_name }) =>
              marked(
                <Avatar size="2xs" src={getFileURL(avatar_url)} alt={display_name} fallback={display_name[0]} />,
                display_name
              )
            )
        )}
        {row(StartDateOutline, t("common.order_by.start_date"), renderFormattedDate(start_date))}
        {row(DueDateOutline, t("common.order_by.due_date"), renderFormattedDate(target_date))}
        {row(
          LabelsOutline,
          t("common.labels"),
          labels.length > 0 &&
            labels.map((label) =>
              marked(
                <span
                  className="size-2 shrink-0 rounded-full"
                  style={{ backgroundColor: label.color }}
                  aria-hidden="true"
                />,
                labelName(label)
              )
            )
        )}
        {creator && row(UserOutline, t("common.created_by"), <bdi>{creator}</bdi>)}
        {row(CreatedAtOutline, t("common.created_on"), dateAndTime(item.created_at))}
      </div>
      <ItemFields item={item} />
      <ItemMeeting item={item} />
    </aside>
  );
});

/** What `ActivityMessage` has a sentence for. Plane's item page leaves out the others as well. */
const KNOWN = new Set(
  (
    "archived_at assignees attachment blocked_by blocking cycles description duplicate estimate_point inbox labels " +
    "link modules name parent priority relates_to start_date state target_date"
  ).split(" ")
);
const withKnownField = (change: IIssueActivity): IIssueActivity => ({
  ...change,
  field: change.field?.startsWith("estimate_") ? "estimate_point" : change.field === "intake" ? "inbox" : change.field,
});

/** Comments and changes in one line of time, as Plane shows them first. */
function History({ item: { comments, activity, pz } }: Props) {
  const { t } = useTranslation();
  const editor = useEditorPlace();
  const changes = activity.map(withKnownField).filter(({ field }) => !field || KNOWN.has(field));
  const entries = sortBy(
    [
      ...comments.map((comment) => ({ id: comment.id, at: comment.created_at, comment, change: null })),
      ...changes.map((change) => ({ id: change.id, at: String(change.created_at), comment: null, change })),
    ],
    ({ at }) => new Date(at).getTime()
  );
  if (!entries.length)
    return <p className="text-body-xs-regular text-tertiary">{t("activity_empty_state.no_activity")}</p>;

  return entries.map(({ id, at, comment, change }, index) => {
    const isLast = index === entries.length - 1;
    const time = (
      <ActivityTimelineTimestamp tooltip={dateAndTime(at)}>{calculateTimeAgo(at)}</ActivityTimelineTimestamp>
    );
    if (change)
      return (
        <ActivityTimelineItem
          key={id}
          icon={change.field ? <ActivityIcon activity={change} /> : <WorkItemsOutline />}
          actor={<bdi>{change.actor_detail?.display_name}</bdi>}
          timestamp={time}
          showConnector={!isLast}
        >
          <Change change={change} />
        </ActivityTimelineItem>
      );
    const { actor_detail: author, edited_at } = comment;
    const text = withPictures(pz.number, comment.comment_html, t("pz-emergency:picture"));
    return (
      <ActivityCommentCard
        key={id}
        showConnector={!isLast}
        avatar={
          <Avatar
            size="2xs"
            src={getFileURL(author.avatar_url)}
            alt={author.display_name}
            fallback={author.display_name[0]}
          />
        }
        header={
          <ActivityCommentHeader
            author={<bdi>{author.display_name}</bdi>}
            action={t(edited_at ? "pz-emergency:commented_edited" : "pz-emergency:commented")}
            timestamp={time}
          />
        }
      >
        <LiteTextEditor
          key={text}
          editable={false}
          id={id}
          initialValue={text}
          containerClassName="p-0!"
          parentClassName="border-none"
          displayConfig={{ fontSize: "small-font" }}
          {...editor}
        />
      </ActivityCommentCard>
    );
  });
}

/** Plane's sentence about a change, or one of ours where Plane's links into the project. */
function Change({ change }: { change: IIssueActivity }) {
  const { t } = useTranslation();
  const { field, verb, new_value, old_value } = change;
  if (!field) return <>{t("pz-emergency:changes.created")}</>;
  if (field === "archived_at")
    return <>{t(`pz-emergency:changes.${new_value === "restore" ? "restored" : "archived"}`)}</>;
  if (field === "cycles" || field === "modules") {
    const isRemoved = verb === "deleted";
    const name = (isRemoved && old_value) || new_value || "";
    return <>{t(`pz-emergency:changes.${field}.${isRemoved ? "removed" : "added"}`, { name })}</>;
  }
  return <ActivityMessage activity={change} />;
}
