// SPDX-License-Identifier: AGPL-3.0-only

import type { ReactNode } from "react";
import { observer } from "mobx-react";
import { Icon } from "@makeplane/propel/components/icon";
import {
  AttachOutline,
  CalendarOutline,
  ClockOutline,
  CloseCircleOutline,
  LinkOutline,
  MembersOutline,
  PhoneOutline,
  PinOutline,
  UserOutline,
  VideoOutline,
  WarningTriangleOutline,
} from "@makeplane/propel/icons";
import { useTranslation } from "@plane/i18n";
import { SidebarPropertyListItem } from "@/components/common/layout/sidebar/property-list-item";
import { useUser } from "@/hooks/store/user";
import { FIELD_ICONS } from "@/orgdesk/fields/icons";
import type { TField, TFieldValue } from "@/orgdesk/fields/types";
import { FieldValueChip } from "@/orgdesk/fields/value-chip";
import { label } from "@/orgdesk/i18n/label";
import type { TMeetingPerson, TReadOnlyItem, TReadOnlyMeeting } from "@/orgdesk/services/emergency.service";

type Props = { item: TReadOnlyItem };

const Group = ({ title, children }: { title: string; children: ReactNode }) => (
  <section className="mt-6 flex flex-col gap-2">
    <h3 className="mb-3 text-body-sm-semibold text-primary">{title}</h3>
    {children}
  </section>
);

const Row = ({ icon, name, children }: { icon: typeof UserOutline; name: string; children: ReactNode }) => (
  <SidebarPropertyListItem icon={icon} label={name}>
    <span className="flex min-w-0 flex-wrap items-center gap-x-3 gap-y-1 text-body-xs-regular text-primary">
      {children}
    </span>
  </SidebarPropertyListItem>
);

/** Only an address of the web opens from here. */
const isWebAddress = (text: string) => /^https?:\/\//i.test(text);

/** The custom fields that hold a value on this item, as the server chose them for this reader. */
export const ItemFields = observer(function ItemFields({ item }: Props) {
  const { t, currentLocale } = useTranslation();
  const { fields, values } = item.od;
  if (!fields.length) return null;
  return (
    <Group title={t("od-field-settings:title")}>
      {fields.map((field) => (
        <Row key={field.id} icon={FIELD_ICONS[field.type]} name={label(field.name, currentLocale)}>
          <FieldValue field={field} value={values[field.id]} item={item} />
        </Row>
      ))}
    </Group>
  );
});

function FieldValue({ field, value, item }: { field: TField; value: TFieldValue | undefined; item: TReadOnlyItem }) {
  // A long text is read here, so it wraps where a chip would cut it.
  if (field.type === "long_text" || field.type === "text")
    return (
      <bdi className="min-w-0 break-words whitespace-pre-wrap" dir="auto">
        {String(value ?? "")}
      </bdi>
    );
  if (field.type === "link" && typeof value === "string" && isWebAddress(value))
    return (
      <a
        href={value}
        target="_blank"
        rel="noopener noreferrer"
        className="min-w-0 break-all text-link-primary hover:text-link-primary-hover"
      >
        {value}
      </a>
    );
  if (field.type === "file" && value && typeof value === "object" && "size" in value) {
    // A file of a field is one of the item's attachments, which this reader may download.
    const file = item.issue_attachments.find(({ id }) => id === value.id);
    if (file)
      return (
        <a href={file.asset_url} download={value.name} className="flex min-w-0 items-center gap-1.5 hover:underline">
          <Icon icon={AttachOutline} size="sm" tint="tertiary" />
          <bdi className="min-w-0 break-words">{value.name}</bdi>
        </a>
      );
  }
  return <FieldValueChip field={field} value={value} />;
}

/** The Meeting part of the item, as on its Properties panel, with nothing that changes it. */
export const ItemMeeting = observer(function ItemMeeting({ item }: Props) {
  const { t, currentLocale } = useTranslation();
  const { data: currentUser } = useUser();
  const meeting = item.od.meeting;
  if (!meeting) return null;
  const zone = currentUser?.user_timezone ?? "UTC";
  const when = (time: string) => moment(time, currentLocale, zone);
  const day = (time: string) => dayOf(time, currentLocale, zone);
  const { moved, cancelled } = meeting;

  return (
    <Group title={t("od-emergency:meeting.title")}>
      {cancelled && (
        <p className="flex items-start gap-1.5 text-body-xs-regular text-danger-primary">
          <Icon icon={CloseCircleOutline} size="sm" />
          <span className="min-w-0 break-words">
            {t(`od-emergency:meeting.cancelled.${cancelled.by || "unknown"}`, { date: day(cancelled.at) })}
            {cancelled.reason && (
              <>
                {" "}
                <bdi dir="auto">{t("od-emergency:meeting.cancelled.reason", { reason: cancelled.reason })}</bdi>
              </>
            )}
          </span>
        </p>
      )}
      {moved && (
        <p className="flex items-start gap-1.5 text-body-xs-regular text-warning-primary">
          <Icon icon={WarningTriangleOutline} size="sm" />
          <span className="min-w-0 break-words">
            {t("od-emergency:meeting.moved", { date: day(moved.at), old: when(moved.from) })}
          </span>
        </p>
      )}
      <Row icon={CalendarOutline} name={t("od-emergency:meeting.starts")}>
        {when(meeting.starts_at)}
      </Row>
      <Row icon={ClockOutline} name={t("od-emergency:meeting.ends")}>
        {when(meeting.ends_at)}
      </Row>
      <p className="text-caption-sm-regular text-tertiary">
        {t("od-emergency:meeting.time_zone", { zone: "\u2068" + zone + "\u2069" })}
      </p>
      <Place meeting={meeting} />
      {meeting.join_url && isWebAddress(meeting.join_url) && (
        <Row icon={LinkOutline} name={t("od-emergency:meeting.join_link")}>
          <a
            href={meeting.join_url}
            target="_blank"
            rel="noopener noreferrer"
            className="text-body-xs-medium text-link-primary hover:text-link-primary-hover"
          >
            {t("od-emergency:meeting.join")}
          </a>
        </Row>
      )}
      {meeting.hosts.length > 0 && (
        <Row icon={UserOutline} name={t("od-emergency:meeting.hosts")}>
          <bdi className="min-w-0 break-words">
            {meeting.hosts.map(({ name }) => name).join(currentLocale === "ar" ? "، " : ", ")}
          </bdi>
        </Row>
      )}
      <Participants meeting={meeting} />
    </Group>
  );
});

function Place({ meeting }: { meeting: TReadOnlyMeeting }) {
  const { t } = useTranslation();
  const { place_kind, place } = meeting;
  const icon = place_kind === "phone" ? PhoneOutline : place_kind === "online" ? VideoOutline : PinOutline;
  if (!place && place_kind !== "phone") return null;
  return (
    <Row icon={icon} name={t("od-emergency:meeting.place")}>
      {place ? (
        <bdi className="min-w-0 break-words" dir="auto">
          {place}
        </bdi>
      ) : (
        t("od-emergency:meeting.phone")
      )}
    </Row>
  );
}

function Participants({ meeting }: { meeting: TReadOnlyMeeting }) {
  const { t } = useTranslation();
  const { people, more_people, emptied } = meeting;
  return (
    <Row icon={MembersOutline} name={t("od-emergency:meeting.participants")}>
      <span className="flex min-w-0 flex-col gap-2">
        {emptied === "people" ? (
          <span className="text-tertiary">{t("od-emergency:meeting.people_removed")}</span>
        ) : people.length === 0 ? (
          <span className="text-tertiary">{t("od-emergency:meeting.nobody")}</span>
        ) : (
          <ul className="flex flex-col gap-2">
            {people.map((person) => (
              <Person key={`${person.kind} ${person.email} ${person.name}`} person={person} />
            ))}
          </ul>
        )}
        {more_people > 0 && (
          <span className="text-tertiary">{t("od-emergency:meeting.more", { count: more_people })}</span>
        )}
        {emptied === "answers" && <span className="text-tertiary">{t("od-emergency:meeting.answers_removed")}</span>}
      </span>
    </Row>
  );
}

function Person({ person }: { person: TMeetingPerson }) {
  const { t } = useTranslation();
  const { name, email, user_id, answers } = person;
  return (
    <li className="flex min-w-0 flex-col gap-0.5">
      <bdi className="break-words" dir="auto">
        {name}
      </bdi>
      {email && (
        <span className="break-all text-tertiary" dir="ltr">
          {email}
        </span>
      )}
      {user_id && <span className="text-tertiary">{t("od-emergency:meeting.inside")}</span>}
      {answers.length > 0 && (
        <details>
          <summary className="cursor-pointer text-body-xs-medium text-secondary">
            {t("od-emergency:meeting.answers")}
          </summary>
          <dl className="mt-1 flex flex-col gap-1 ps-3">
            {answers.map(({ question, answer }) => (
              <div key={`${question}\n${answer}`}>
                <dt className="text-tertiary" dir="auto">
                  {question}
                </dt>
                <dd className="break-words whitespace-pre-wrap" dir="auto">
                  {answer}
                </dd>
              </div>
            ))}
          </dl>
        </details>
      )}
    </li>
  );
}

const gregory = { numberingSystem: "latn", calendar: "gregory" } as const;

/** "Tue, 19 Jan 2027, 10:00" in the reader's own time zone, which the section names. */
export const moment = (time: string, locale: string, timeZone: string): string =>
  new Intl.DateTimeFormat(locale, {
    ...gregory,
    weekday: "short",
    day: "numeric",
    month: "short",
    year: "numeric",
    hour: "numeric",
    minute: "2-digit",
    timeZone,
  }).format(new Date(time));

/** "12 Jan 2027", the day in the reader's own time zone. */
export const dayOf = (time: string, locale: string, timeZone: string): string =>
  new Intl.DateTimeFormat(locale, { ...gregory, day: "numeric", month: "short", year: "numeric", timeZone }).format(
    new Date(time)
  );
