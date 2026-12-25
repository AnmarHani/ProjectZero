// SPDX-License-Identifier: AGPL-3.0-only

import { Badge } from "@makeplane/propel/components/badge";
import { Button } from "@makeplane/propel/components/button";
import { Icon } from "@makeplane/propel/components/icon";
import { IconButton } from "@makeplane/propel/components/icon-button";
import { Menu, MenuContent, MenuItem, MenuTrigger } from "@makeplane/propel/components/menu";
import { MoreHorizontalOutline } from "@makeplane/propel/icons";
import { useTranslation } from "@plane/i18n";
import { calculateTimeAgo, cn } from "@plane/utils";
import { dateAndTime } from "@/projectzero/i18n/dates";
import { isolated } from "@/projectzero/i18n/label";
import { areasFor, hasAll, isEndingSoon } from "./model";
import type { TArea, TLevel, TToken } from "./types";
import { useAreas } from "./use-tokens";

type TAct = (token: TToken) => void;
type Props = {
  tokens: TToken[];
  /** Of the list, for screen readers. */
  label: string;
  /** Whose each token is, in the list of the whole organization. */
  showsPerson?: boolean;
  onChange?: TAct;
  onRotate?: TAct;
  onRevoke: TAct;
};

export function TokenList({ tokens, label, ...row }: Props) {
  return (
    <ul aria-label={label} className="flex flex-col divide-y divide-subtle rounded-lg border border-subtle">
      {tokens.map((token) => (
        <TokenRow key={token.id} token={token} {...row} />
      ))}
    </ul>
  );
}

function TokenRow({
  token,
  showsPerson,
  onChange,
  onRotate,
  onRevoke,
}: Omit<Props, "tokens" | "label"> & { token: TToken }) {
  const { t } = useTranslation();
  const { data: areas = [] } = useAreas();
  const { name, person, places, program, secrets, state, expires_at: end, last_used_at: used } = token;
  const [secret, before] = secrets;

  return (
    <li className="flex items-start gap-2 px-4 py-3">
      <div className="flex min-w-0 flex-1 flex-col gap-x-6 gap-y-2 text-body-xs-regular text-secondary sm:flex-row">
        <div className="flex min-w-0 flex-1 flex-col gap-1">
          <div className="flex min-w-0 flex-wrap items-center gap-2">
            <bdi className="min-w-0 text-body-sm-medium break-words text-primary">{name}</bdi>
            {state !== "live" && (
              <Badge
                size="sm"
                variant={state === "ended" ? "danger" : "warning"}
                label={t(`pz-tokens:state.${state}`)}
              />
            )}
          </div>
          {showsPerson && (
            <p className="break-words [unicode-bidi:isolate]">
              <bdi>{person.display_name}</bdi>{" "}
              {token.service_account && <span className="text-tertiary">({t("pz-tokens:account.one")})</span>}
            </p>
          )}
          {program && (
            <p className="break-words">
              {t("pz-tokens:connected", { name: isolated(program.name), host: isolated(program.host) })}
            </p>
          )}
          <p className="break-words">{whatOf(token, areasFor(areas, token.service_account), t)}</p>
          <p className="break-words text-tertiary">
            {places
              ? `${t("pz-tokens:only_in")} ${places
                  .map(({ kind, label }) => isolated(label ?? t(`pz-tokens:hidden.${kind}`)))
                  .join(t("pz-tokens:comma"))}`
              : t("pz-tokens:everywhere")}
          </p>
        </div>
        <div className="flex shrink-0 flex-col gap-1 text-tertiary sm:w-56">
          <p>{used ? t("pz-tokens:used", { when: calculateTimeAgo(used) }) : t("pz-tokens:never_used")}</p>
          <p className={cn(isEndingSoon(token) && "text-warning-primary")}>
            {end
              ? t(state === "ended" ? "pz-tokens:ended_at" : "pz-tokens:ends_at", { date: dateAndTime(end) })
              : t("pz-tokens:never_ends")}
          </p>
          {secret && (
            <p>
              {t("pz-tokens:secret_of")}{" "}
              <bdi dir="ltr" className="font-code">
                {t("pz-tokens:masked", { end: secret.last_four })}
              </bdi>
            </p>
          )}
          {before?.ends_at && <p>{t("pz-tokens:old_secret", { date: dateAndTime(before.ends_at) })}</p>}
        </div>
      </div>
      {onChange || onRotate ? (
        <Menu>
          <MenuTrigger
            render={
              <IconButton
                variant="ghost"
                size="sm"
                aria-label={t("pz-units:more", { name })}
                icon={<Icon icon={MoreHorizontalOutline} />}
              />
            }
          />
          <MenuContent side="bottom" align="end">
            {onChange && <MenuItem label={t("pz-tokens:change.do")} onClick={() => onChange(token)} />}
            {/* A connection renews its secrets by itself. */}
            {onRotate && !program && <MenuItem label={t("pz-tokens:rotate.menu")} onClick={() => onRotate(token)} />}
            <MenuItem label={t("pz-tokens:revoke.menu")} onClick={() => onRevoke(token)} />
          </MenuContent>
        </Menu>
      ) : (
        <Button
          variant="secondary"
          size="sm"
          stretch="auto"
          label={t("pz-tokens:revoke.do")}
          aria-label={t("pz-tokens:revoke.of", { name, person: person.display_name })}
          onClick={() => onRevoke(token)}
        />
      )}
    </li>
  );
}

/** "Reads: Docs, Requests. Reads and changes: Work items." */
function whatOf({ areas }: TToken, offered: TArea[], t: (key: string, values?: Record<string, unknown>) => string) {
  if (hasAll(areas, offered, "write")) return t("pz-tokens:what.all_write");
  const names = (level: TLevel) =>
    Object.entries(areas)
      .filter(([, given]) => given === level)
      .map(([area]) => offered.find((each) => each.area === area)?.name ?? area);
  if (Object.values(areas).every((level) => level === "read") && hasAll(areas, offered, "read"))
    return t("pz-tokens:what.all_read");
  return (["read", "write"] as const)
    .filter((level) => names(level).length > 0)
    .map((level) => t(`pz-tokens:what.${level}`, { areas: names(level).join(t("pz-tokens:comma")) }))
    .join(" ");
}
