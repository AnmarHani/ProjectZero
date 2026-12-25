// SPDX-License-Identifier: AGPL-3.0-only

import { useState } from "react";
import { observer } from "mobx-react";
import { Banner } from "@makeplane/propel/components/banner";
import { Button } from "@makeplane/propel/components/button";
import { TextAreaField } from "@makeplane/propel/components/text-area-field";
import { useTranslation } from "@plane/i18n";
import { cn, copyTextToClipboard } from "@plane/utils";
import { useInstance } from "@/hooks/store/use-instance";
import { useMember } from "@/hooks/store/use-member";
import { useWorkspace } from "@/hooks/store/use-workspace";
import { useRoleCatalogue } from "@/projectzero/access/use-roles";
import { ImportDialog } from "@/projectzero/people/import-dialog";
import type { TPzError } from "@/projectzero/services/pz-api.service";
import { peopleService } from "@/projectzero/services/people.service";
import type { TNewInvitation } from "@/projectzero/services/people.service";
import { useAccess } from "@/projectzero/store/use-access";
import { StepFrame } from "../guide/step-frame";
import type { TStepProps } from "../guide/step-frame";

const isEmail = (text: string) => /^[^@\s]+@[^@\s]+\.[^@\s]+$/.test(text);

/** Colleagues are invited by their address, some of them as Admin. Whoever works without email gets the links here. */
export const PeopleStep = observer(function PeopleStep({ slug, nav }: TStepProps) {
  const { t } = useTranslation();
  const { can } = useAccess();
  const { config } = useInstance();
  const [typed, setTyped] = useState("");
  const [admins, setAdmins] = useState<string[]>([]);
  const [error, setError] = useState("");
  const [invited, setInvited] = useState<TNewInvitation[]>([]);
  const [isImporting, setIsImporting] = useState(false);
  const mayMakeAdmins = can("org.admins.manage");
  const { data: roles } = useRoleCatalogue();
  const adminRole = mayMakeAdmins && roles?.roles.find(({ key }) => key === "admin")?.id;

  const emails = [...new Set(typed.split(/[\s,;،]+/).filter(Boolean))];

  const send = async () => {
    if (emails.length === 0) return true;
    const wrong = emails.find((email) => !isEmail(email));
    if (wrong) {
      setError(t("pz-people:invite.not_an_address", { value: wrong }));
      return false;
    }
    const chosen = emails.filter((email) => adminRole && admins.includes(email));
    const others = emails.filter((email) => !chosen.includes(email));
    const made: TNewInvitation[] = [];
    try {
      if (others.length > 0) made.push(...(await peopleService.invite(slug, others)));
      if (chosen.length > 0)
        made.push(
          ...(await peopleService.invite(slug, chosen, {
            grants: [{ role: adminRole as string, place: { organization: true } }],
          }))
        );
    } catch (refusal) {
      const { details } = refusal as TPzError;
      if (!(details?.fields as { emails?: unknown })?.emails) throw refusal;
      setError(t("pz-people:invite.check_addresses"));
    }
    // What went out is shown, also when the second half was refused.
    setInvited((before) => [...made, ...before]);
    setTyped(emails.filter((email) => !made.some((one) => one.email === email.toLowerCase())).join("\n"));
    return false;
  };

  return (
    <StepFrame
      nav={nav}
      title={t("pz-setup:steps.people.title")}
      about={t("pz-setup:steps.people.about")}
      onContinue={send}
      hasForms={isImporting}
      continueLabel={emails.length > 0 ? t("pz-people:invite.send", { count: emails.length }) : undefined}
      stage={<PeoplePicture emails={emails.filter(isEmail)} admins={admins} invited={invited} />}
    >
      {invited.length > 0 && <Links invitations={invited} byEmail={!!config?.is_smtp_configured} />}
      <TextAreaField
        size="lg"
        rows={4}
        dir="ltr"
        label={t("pz-people:invite.emails")}
        description={t("pz-setup:steps.people.emails_about")}
        placeholder={"sara@example.com\nomar@example.com"}
        value={typed}
        onChange={(event) => {
          setTyped(event.target.value);
          setError("");
        }}
        error={error || undefined}
      />
      {adminRole && emails.some(isEmail) && (
        <div className="flex flex-col gap-2">
          <span id="setup-admins" className="text-body-xs-medium text-secondary">
            {t("pz-setup:steps.people.admins")}
          </span>
          <div role="group" aria-labelledby="setup-admins" className="flex flex-wrap gap-2">
            {emails.filter(isEmail).map((email) => {
              const isAdmin = admins.includes(email);
              return (
                <button
                  key={email}
                  type="button"
                  aria-pressed={isAdmin}
                  onClick={() => setAdmins(isAdmin ? admins.filter((one) => one !== email) : [...admins, email])}
                  className={cn(
                    "max-w-full truncate rounded-full border border-subtle px-3 py-1.5 text-body-xs-medium text-secondary hover:border-strong",
                    { "border-accent-strong bg-accent-subtle text-accent-primary": isAdmin }
                  )}
                >
                  <bdi>{email}</bdi>
                </button>
              );
            })}
          </div>
          <p className="text-caption-md-regular text-tertiary">{t("pz-setup:steps.people.admins_about")}</p>
        </div>
      )}
      <div>
        <Button
          variant="secondary"
          size="md"
          stretch="auto"
          label={t("pz-setup:steps.people.file")}
          onClick={() => setIsImporting(true)}
        />
      </div>
      {isImporting && (
        <ImportDialog
          slug={slug}
          onInvited={async (made) => {
            setInvited((before) => [...made, ...before]);
            setIsImporting(false);
          }}
          onClose={() => setIsImporting(false)}
        />
      )}
    </StepFrame>
  );
});

/** The links of new invitations, this once: the server keeps none of them. */
function Links({ invitations, byEmail }: { invitations: TNewInvitation[]; byEmail: boolean }) {
  const { t } = useTranslation();
  const [copied, setCopied] = useState("");
  const copy = async (id: string, text: string) => {
    await copyTextToClipboard(text);
    setCopied(id);
  };
  return (
    <section className="flex flex-col gap-3 rounded-lg border border-subtle p-4">
      <Banner
        role="status"
        variant="info"
        placement="inline"
        title={t("pz-people:links.title", { count: invitations.length })}
        description={t(byEmail ? "pz-people:links.with_email" : "pz-people:links.without_email")}
      />
      <ul className="flex max-h-48 flex-col divide-y divide-subtle overflow-y-auto">
        {invitations.map(({ id, email, link }) => (
          <li key={id} className="flex items-center justify-between gap-3 py-2">
            <bdi className="min-w-0 truncate text-body-xs-regular text-primary">{email}</bdi>
            <Button
              variant="secondary"
              size="sm"
              stretch="auto"
              label={t(copied === id ? "pz-people:links.copied" : "pz-people:links.copy")}
              aria-label={t("pz-people:links.copy_for", { email })}
              onClick={() => void copy(id, link)}
            />
          </li>
        ))}
      </ul>
      {invitations.length > 1 && (
        <Button
          variant="secondary"
          size="sm"
          stretch="auto"
          label={t(copied === "all" ? "pz-people:links.copied" : "pz-people:links.copy_all")}
          onClick={() => void copy("all", invitations.map(({ email, link }) => `${email}\t${link}`).join("\n"))}
        />
      )}
    </section>
  );
}

const MOST_FACES = 23;

/** Who is here, who has just been invited, and who is being typed. */
const PeoplePicture = observer(function PeoplePicture(props: {
  emails: string[];
  admins: string[];
  invited: TNewInvitation[];
}) {
  const { emails, admins, invited } = props;
  const { t } = useTranslation();
  const { currentWorkspace } = useWorkspace();
  const {
    getUserDetails,
    workspace: { workspaceMemberIds },
  } = useMember();
  const here = (workspaceMemberIds ?? []).flatMap((id) => getUserDetails(id)?.display_name ?? []);
  const faces = [
    ...here.map((name) => ({ key: `here-${name}`, name, kind: "here" as const })),
    ...invited.map(({ id, email }) => ({ key: id, name: email, kind: "invited" as const })),
    ...emails.map((email) => ({ key: email, name: email, kind: "typed" as const })),
  ];
  const left = faces.length - MOST_FACES;

  return (
    <div
      role="img"
      aria-label={t("pz-setup:steps.people.picture", { count: faces.length })}
      className="flex flex-col items-center gap-6 rounded-lg bg-surface-1 p-8 shadow-raised-200"
    >
      <p className="max-w-full truncate rounded-full bg-accent-primary px-5 py-2 text-body-sm-semibold text-on-color">
        {currentWorkspace?.name}
      </p>
      <ul className="flex flex-wrap justify-center gap-4">
        {faces.slice(0, MOST_FACES).map(({ key, name, kind }) => (
          <li key={key} className="pz-arrive flex w-16 flex-col items-center gap-1.5">
            <span
              className={cn(
                "relative grid size-12 place-items-center rounded-full bg-layer-3 text-body-sm-semibold text-secondary",
                {
                  "bg-accent-primary text-on-color": kind === "here",
                  "bg-accent-subtle text-accent-primary": kind === "invited",
                  "border-2 border-dashed border-strong bg-surface-1": kind === "typed",
                }
              )}
            >
              {name[0]?.toUpperCase()}
              {admins.includes(name) && (
                <span className="pz-arrive border-surface-1 absolute -end-1 -bottom-1 grid size-5 place-items-center rounded-full border-2 bg-[#f0a92e] text-[10px] text-[#3d2b06]">
                  ★
                </span>
              )}
            </span>
            <bdi className="w-full truncate text-center text-caption-sm-regular text-tertiary">
              {name.split("@")[0]}
            </bdi>
          </li>
        ))}
        {left > 0 && <li className="grid h-12 w-16 place-items-center text-body-sm-medium text-tertiary">+{left}</li>}
      </ul>
    </div>
  );
});
