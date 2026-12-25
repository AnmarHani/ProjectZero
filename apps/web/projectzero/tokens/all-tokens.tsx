// SPDX-License-Identifier: AGPL-3.0-only

import { useState } from "react";
import useSWR from "swr";
import { Button } from "@makeplane/propel/components/button";
import { ExpandableSearch } from "@makeplane/propel/components/expandable-search";
import { SelectField } from "@makeplane/propel/components/select-field";
import { EmptyStateCompact } from "@plane/blocks/empty-state";
import { Loader } from "@plane/blocks/skeleton";
import { useTranslation } from "@plane/i18n";
import { SettingsHeading } from "@/components/settings/heading";
import { useUser } from "@/hooks/store/user";
import { CouldNotLoad } from "@/projectzero/components/could-not-load";
import type { TPzError } from "@/projectzero/services/pz-api.service";
import { tokensService } from "@/projectzero/services/tokens.service";
import { filtered, STATES, WHOSE } from "./model";
import type { TTokenFilter } from "./model";
import { RevokeDialog } from "./revoke-dialog";
import { TokenRules } from "./rules";
import { TokenList } from "./token-list";
import type { TToken } from "./types";

const STEP = 50;
const EVERYTHING: TTokenFilter = { query: "", whose: "all", state: "all" };

/** The rules for tokens, and every token of the organization without its secret. */
export function AllTokens() {
  const { t } = useTranslation();
  const { data: currentUser } = useUser();
  const {
    data: tokens,
    error,
    mutate,
  } = useSWR<TToken[], TPzError>(currentUser ? ["pz-all-tokens", currentUser.id] : null, tokensService.all);
  const [filter, setFilter] = useState(EVERYTHING);
  const [limit, setLimit] = useState(STEP);
  const [revoking, setRevoking] = useState<TToken>();
  const found = filtered(tokens ?? [], filter);

  const narrow = (more: Partial<TTokenFilter>) => {
    setFilter({ ...filter, ...more });
    setLimit(STEP);
  };

  const body = () => {
    if (error && !tokens) return <CouldNotLoad title={t("pz-tokens:could_not_load")} retry={mutate} />;
    if (!tokens)
      return (
        <Loader className="flex flex-col gap-3">
          <Loader.Item height="84px" />
          <Loader.Item height="84px" />
          <Loader.Item height="84px" />
        </Loader>
      );
    if (tokens.length === 0)
      return (
        <EmptyStateCompact assetKey="token" title={t("pz-tokens:all.empty")} description={t("pz-tokens:all.about")} />
      );
    if (found.length === 0)
      return (
        <EmptyStateCompact
          assetKey="search-compact"
          title={t("pz-tokens:all.none")}
          actions={[{ label: t("pz-tokens:all.show_all"), variant: "secondary", onClick: () => setFilter(EVERYTHING) }]}
        />
      );
    return (
      <>
        <TokenList tokens={found.slice(0, limit)} label={t("pz-tokens:all.title")} showsPerson onRevoke={setRevoking} />
        {found.length > limit && (
          <Button
            variant="secondary"
            size="md"
            stretch="auto"
            label={t("pz-tokens:all.more")}
            onClick={() => setLimit(limit + STEP)}
          />
        )}
      </>
    );
  };

  return (
    <div className="flex flex-col gap-8">
      <TokenRules onChanged={() => void mutate()} />
      <section className="flex flex-col gap-4">
        <SettingsHeading
          variant="h6"
          title={t("pz-tokens:all.title")}
          description={t("pz-tokens:all.about")}
          control={
            tokens &&
            tokens.length > 0 && (
              <ExpandableSearch
                size="md"
                aria-label={t("common.search.label")}
                clearLabel={t("common.clear")}
                placeholder={t("pz-tokens:all.search")}
                value={filter.query}
                onValueChange={(query) => narrow({ query })}
              />
            )
          }
        />
        {tokens && tokens.length > 0 && (
          <div className="flex flex-wrap items-center gap-2">
            <SelectField<TTokenFilter["whose"]>
              aria-label={t("pz-tokens:all.whose")}
              size="md"
              width="fit"
              options={WHOSE.map((value) => ({ value, label: t(`pz-tokens:all.whose_${value}`) }))}
              value={filter.whose}
              onValueChange={(whose) => whose && narrow({ whose })}
            />
            <SelectField<TTokenFilter["state"]>
              aria-label={t("pz-tokens:all.state")}
              size="md"
              width="fit"
              options={STATES.map((value) => ({ value, label: t(`pz-tokens:all.state_${value}`) }))}
              value={filter.state}
              onValueChange={(state) => state && narrow({ state })}
            />
            <span role="status" className="ms-auto text-body-xs-regular text-tertiary">
              {t("pz-tokens:all.count", { count: found.length })}
            </span>
          </div>
        )}
        {body()}
      </section>
      {revoking && (
        <RevokeDialog
          token={revoking}
          revoke={() => tokensService.revokeAny(revoking.id)}
          onRevoked={() => void mutate()}
          onClose={() => setRevoking(undefined)}
        />
      )}
    </div>
  );
}
