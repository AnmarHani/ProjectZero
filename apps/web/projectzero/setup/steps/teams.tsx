// SPDX-License-Identifier: AGPL-3.0-only

import { useState } from "react";
import type { DragEvent } from "react";
import { observer } from "mobx-react";
import useSWR from "swr";
import { Banner } from "@makeplane/propel/components/banner";
import { Button } from "@makeplane/propel/components/button";
import { InputField } from "@makeplane/propel/components/input-field";
import { useTranslation } from "@plane/i18n";
import { cn } from "@plane/utils";
import { useMember } from "@/hooks/store/use-member";
import { useReason } from "@/projectzero/components/reason-dialog";
import { CouldNotLoad } from "@/projectzero/components/could-not-load";
import type { TPzError } from "@/projectzero/services/pz-api.service";
import { unitService } from "@/projectzero/services/unit.service";
import type { TUnit } from "@/projectzero/services/unit.service";
import { useReloadAccess } from "@/projectzero/store/use-access";
import { StepFrame } from "../guide/step-frame";
import type { TStepProps } from "../guide/step-frame";
import { StepLoader } from "../guide/step-loader";

const ARABIC = /[\u0600-\u06ff]/;
/** What was typed is in one language. The other one stays free, and the app falls back to this. */
const nameOf = (text: string) => (ARABIC.test(text) ? { en: "", ar: text } : { en: text, ar: "" });

/** People who work together. A person is dragged into a team, or chosen first and then the team. */
export const TeamsStep = observer(function TeamsStep({ nav }: TStepProps) {
  const { t } = useTranslation();
  const {
    getUserDetails,
    workspace: { workspaceMemberIds },
  } = useMember();
  const reloadAccess = useReloadAccess();
  const { withReason, reasonDialog } = useReason();
  const teams = useSWR(["pz-units", "teams"], () => unitService.list("teams"));
  const departments = useSWR(["pz-units", "departments"], () => unitService.list("departments"));
  const [typed, setTyped] = useState("");
  const [person, setPerson] = useState<string | null>(null);
  const [isBusy, setIsBusy] = useState(false);
  const [problem, setProblem] = useState("");

  if (teams.error || departments.error)
    return (
      <CouldNotLoad
        title={t("pz-setup:could_not_load")}
        retry={() => Promise.all([teams.mutate(), departments.mutate()])}
      />
    );
  if (!teams.data || !departments.data) return <StepLoader />;

  const missing = departments.data.filter(({ id }) => !teams.data?.some(({ department }) => department?.id === id));
  const people = (workspaceMemberIds ?? []).flatMap((id) => {
    const found = getUserDetails(id);
    return found ? [{ id, name: found.display_name }] : [];
  });

  const run = async (work: () => Promise<unknown>) => {
    setIsBusy(true);
    setProblem("");
    try {
      await work();
      await Promise.all([teams.mutate(), reloadAccess()]);
    } catch (error) {
      setProblem((error as TPzError).message || t("pz-settings:try_again"));
    }
    setIsBusy(false);
  };
  const add = () => {
    const name = typed.trim();
    if (!name) return;
    void run(async () => {
      await unitService.create("teams", { name: nameOf(name), department: null });
      setTyped("");
    });
  };
  const addForEach = () =>
    run(async () => {
      for (const { id, name } of missing)
        // One after the other, because the server makes such changes in turn.
        // oxlint-disable-next-line no-await-in-loop
        await unitService.create("teams", { name: { en: name.en, ar: name.ar }, department: id });
    });
  const join = (team: string, who: string) => {
    setPerson(null);
    void run(() => withReason((reason) => unitService.addMember("teams", team, who, reason)));
  };

  return (
    <StepFrame
      nav={nav}
      title={t("pz-setup:steps.teams.title")}
      about={t("pz-setup:steps.teams.about")}
      stage={
        <div className="flex flex-col gap-5">
          <ul className="flex flex-wrap justify-center gap-2" aria-label={t("pz-setup:steps.teams.people")}>
            {people.map(({ id, name }) => (
              <li key={id}>
                <button
                  type="button"
                  draggable
                  onDragStart={(event) => {
                    event.dataTransfer.setData("text/plain", id);
                    setPerson(id);
                  }}
                  onDragEnd={() => setPerson(null)}
                  onClick={() => setPerson(person === id ? null : id)}
                  aria-pressed={person === id}
                  className={cn(
                    "flex max-w-48 cursor-grab items-center gap-2 rounded-full bg-surface-1 py-1.5 ps-1.5 pe-3.5 text-body-xs-medium text-primary shadow-raised-100 active:cursor-grabbing",
                    { "bg-[#f0a92e] text-[#3d2b06]": person === id }
                  )}
                >
                  <span className="grid size-6 shrink-0 place-items-center rounded-full bg-accent-primary text-caption-sm-medium text-on-color">
                    {name[0]?.toUpperCase()}
                  </span>
                  <bdi className="truncate">{name}</bdi>
                </button>
              </li>
            ))}
          </ul>
          <p className="text-center text-body-xs-regular text-secondary" role="status">
            {person
              ? t("pz-setup:steps.teams.choose_team", { name: people.find(({ id }) => id === person)?.name ?? "" })
              : t("pz-setup:steps.teams.drag")}
          </p>
          {teams.data.length === 0 ? (
            <p className="mx-auto rounded-lg border-2 border-dashed border-strong px-8 py-6 text-body-sm-regular text-tertiary">
              {t("pz-setup:steps.teams.nothing")}
            </p>
          ) : (
            <ul className="grid grid-cols-2 gap-3">
              {teams.data.map((team) => (
                <TeamBox key={team.id} team={team} person={person} onJoin={(who) => join(team.id, who)} />
              ))}
            </ul>
          )}
        </div>
      }
    >
      {problem && <Banner role="alert" variant="danger" placement="inline" title={problem} />}
      {missing.length > 0 && (
        <div className="flex flex-col items-start gap-2 rounded-lg border border-subtle p-4">
          <p className="text-body-sm-regular text-secondary">{t("pz-setup:steps.teams.for_each_about")}</p>
          <Button
            variant="secondary"
            size="lg"
            stretch="auto"
            label={t("pz-setup:steps.teams.for_each", { count: missing.length })}
            loading={isBusy}
            onClick={() => void addForEach()}
          />
        </div>
      )}
      <div className="flex items-end gap-2">
        <div className="min-w-0 flex-1">
          <InputField
            size="lg"
            orientation="vertical"
            maxLength={255}
            label={t("pz-setup:steps.teams.name")}
            placeholder={t("pz-setup:steps.teams.example")}
            value={typed}
            onChange={(event) => setTyped(event.target.value)}
            onKeyDown={(event) => {
              if (event.key !== "Enter" || !typed.trim()) return;
              event.preventDefault();
              add();
            }}
          />
        </div>
        <Button
          variant="secondary"
          size="lg"
          stretch="auto"
          label={t("pz-setup:add")}
          disabled={!typed.trim() || isBusy}
          onClick={add}
        />
      </div>
      {reasonDialog}
    </StepFrame>
  );
});

function TeamBox({ team, person, onJoin }: { team: TUnit; person: string | null; onJoin: (who: string) => void }) {
  const { t } = useTranslation();
  const [isOver, setIsOver] = useState(false);
  const { data: members } = useSWR(["pz-unit-members", "teams", team.id, team.member_count], () =>
    unitService.members("teams", team.id)
  );
  const drop = (event: DragEvent) => {
    event.preventDefault();
    setIsOver(false);
    const who = event.dataTransfer.getData("text/plain");
    if (who) onJoin(who);
  };
  return (
    <li>
      <button
        type="button"
        disabled={!person && !isOver}
        onClick={() => person && onJoin(person)}
        onDragOver={(event) => {
          event.preventDefault();
          setIsOver(true);
        }}
        onDragLeave={() => setIsOver(false)}
        onDrop={drop}
        className={cn(
          "pz-arrive flex min-h-28 w-full min-w-0 flex-col gap-3 rounded-lg border-2 border-transparent bg-surface-1 p-3.5 text-start shadow-raised-100 transition-colors",
          { "border-dashed border-accent-strong": !!person, "bg-accent-subtle": isOver }
        )}
      >
        <span className="w-full truncate text-body-sm-semibold text-primary">{team.name.label}</span>
        <span className="flex flex-wrap items-center gap-1">
          {members?.slice(0, 8).map(({ id, display_name }) => (
            <span
              key={id}
              title={display_name}
              className="pz-arrive grid size-7 place-items-center rounded-full bg-accent-primary text-caption-md-medium text-on-color"
            >
              {display_name[0]?.toUpperCase()}
            </span>
          ))}
          {!members?.length && (
            <span className="text-caption-md-regular text-tertiary">{t("pz-setup:steps.teams.empty")}</span>
          )}
          {(members?.length ?? 0) > 8 && (
            <span className="text-caption-md-medium text-tertiary">+{members!.length - 8}</span>
          )}
        </span>
      </button>
    </li>
  );
}
