// SPDX-License-Identifier: AGPL-3.0-only

import { useState } from "react";
import Link from "next/link";
import { useParams } from "react-router";
import { Icon } from "@makeplane/propel/components/icon";
import { IconButton } from "@makeplane/propel/components/icon-button";
import { SelectField } from "@makeplane/propel/components/select-field";
import { CloseOutline } from "@makeplane/propel/icons";
import { setToast } from "@plane/blocks/toast";
import { useTranslation } from "@plane/i18n";
import { SettingsHeading } from "@/components/settings/heading";
import { clientsService } from "@/projectzero/services/clients.service";
import type { TPzError } from "@/projectzero/services/pz-api.service";
import { ClientLogo } from "./client-logo";
import { refreshClients, useClientChoices, useProjectClients } from "./use-clients";

/** The clients a project is done for, on its General settings. Whoever may open the project sees them;
 * whoever manages it chooses them. */
export function ProjectZeroProjectClients({ projectId }: { projectId: string }) {
  const { t } = useTranslation();
  const { workspaceSlug = "" } = useParams();
  const { data, error, mutate } = useProjectClients(projectId);
  const canSet = !!data?.can.includes("set");
  const { data: choices } = useClientChoices(canSet);
  const [busy, setBusy] = useState(false);

  // Nothing to show to whoever cannot open the project, and nothing to ask about when the server cannot say.
  if (error || !data) return null;
  if (!canSet && data.clients.length === 0) return null;

  const chosen = new Set(data.clients.map(({ id }) => id));
  const offered = (choices ?? []).filter(({ id }) => !chosen.has(id));

  const save = async (ids: string[]) => {
    setBusy(true);
    try {
      await mutate(await clientsService.setForProject(projectId, ids), { revalidate: false });
      void refreshClients();
    } catch (refusal) {
      setToast({
        type: "error",
        title: t("pz-clients:project.not_saved"),
        message: (refusal as TPzError).message || t("pz-common:try_again"),
      });
    } finally {
      setBusy(false);
    }
  };

  return (
    <section className="mt-8 flex flex-col gap-3">
      <SettingsHeading
        variant="h6"
        title={t("pz-clients:project.title")}
        description={t(canSet ? "pz-clients:project.about" : "pz-clients:project.about_reader")}
      />
      {data.clients.length > 0 ? (
        <ul className="flex flex-wrap gap-2">
          {data.clients.map((client) => (
            <li
              key={client.id}
              className="flex items-center gap-2 rounded-md border border-subtle bg-layer-1 py-1 ps-1.5 pe-1"
            >
              <ClientLogo client={client} />
              <Link
                href={`/${workspaceSlug}/clients/${client.id}`}
                className="text-body-sm-medium text-primary hover:underline"
              >
                <bdi>{client.name}</bdi>
              </Link>
              {canSet && (
                <IconButton
                  variant="ghost"
                  size="sm"
                  icon={<Icon icon={CloseOutline} />}
                  aria-label={t("pz-clients:project.remove", { name: client.name })}
                  disabled={busy}
                  onClick={() => void save(data.clients.filter(({ id }) => id !== client.id).map(({ id }) => id))}
                />
              )}
            </li>
          ))}
        </ul>
      ) : (
        <p className="text-body-sm-regular text-secondary">{t("pz-clients:project.none")}</p>
      )}
      {canSet && (
        <div className="max-w-sm">
          <SelectField
            size="md"
            label={t("pz-clients:project.add")}
            placeholder={t(offered.length ? "pz-clients:project.choose" : "pz-clients:project.no_more")}
            value={null}
            disabled={busy || offered.length === 0}
            onValueChange={(id) => id && void save([...chosen, id])}
            options={offered.map(({ id, name }) => ({ value: id, label: name }))}
          />
        </div>
      )}
    </section>
  );
}
