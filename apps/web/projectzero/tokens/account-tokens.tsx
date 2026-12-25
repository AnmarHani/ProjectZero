// SPDX-License-Identifier: AGPL-3.0-only

import { useState } from "react";
import type { ReactNode } from "react";
import { Button } from "@makeplane/propel/components/button";
import { EmptyStateCompact } from "@plane/blocks/empty-state";
import { Loader } from "@plane/blocks/skeleton";
import { useTranslation } from "@plane/i18n";
import { CouldNotLoad } from "@/projectzero/components/could-not-load";
import { tokensService } from "@/projectzero/services/tokens.service";
import { RevokeDialog } from "./revoke-dialog";
import { RotateDialog } from "./rotate-dialog";
import { SecretDialog } from "./secret-dialog";
import { TokenDialog } from "./token-dialog";
import { TokenList } from "./token-list";
import type { TNewToken, TServiceAccountDetail, TToken } from "./types";
import { useTokens } from "./use-tokens";

type TOpen = { act: "make" } | { act: "change" | "rotate" | "revoke"; token: TToken };

type Props = {
  /** Whose tokens these are, if not the reader's own. */
  account?: TServiceAccountDetail;
  /** Why no token can be made now. Those that are there can still be changed and revoked. */
  closed?: ReactNode;
  about: string;
  /** The title of the section, with the button for a new token in it. */
  heading: (control: ReactNode) => ReactNode;
  onChanged?: () => void;
};

/** The tokens of one account, and everything that can be done with them. */
export function AccountTokens({ account, closed, about, heading, onChanged }: Props) {
  const { t } = useTranslation();
  const { data: tokens, error, mutate } = useTokens(account?.id);
  const [open, setOpen] = useState<TOpen>();
  // Only here and never among what was loaded, so that it is gone when the window closes.
  const [made, setMade] = useState<TNewToken>();

  const close = () => setOpen(undefined);
  const reload = () => {
    void mutate();
    onChanged?.();
  };
  const show = (token: TNewToken) => {
    close();
    setMade(token);
    reload();
  };
  const act = (what: "change" | "rotate" | "revoke") => (token: TToken) => setOpen({ act: what, token });

  const body = () => {
    if (tokens?.length)
      return (
        <TokenList
          tokens={tokens}
          label={t("pz-tokens:title")}
          onChange={act("change")}
          onRotate={closed ? undefined : act("rotate")}
          onRevoke={act("revoke")}
        />
      );
    if (tokens)
      return (
        <EmptyStateCompact assetKey="token" title={t("pz-tokens:empty")} description={about} rootClassName="py-8" />
      );
    if (error) return <CouldNotLoad title={t("pz-tokens:could_not_load")} retry={mutate} />;
    return (
      <Loader className="flex flex-col gap-3">
        <Loader.Item height="84px" />
        <Loader.Item height="84px" />
      </Loader>
    );
  };

  return (
    <section className="flex flex-col gap-4">
      {heading(
        !closed && tokens && (
          <Button
            variant="primary"
            size="md"
            stretch="auto"
            label={t("pz-tokens:new")}
            onClick={() => setOpen({ act: "make" })}
          />
        )
      )}
      {closed}
      {body()}
      {(open?.act === "make" || open?.act === "change") && (
        <TokenDialog
          account={account}
          token={open.act === "change" ? open.token : undefined}
          onMade={show}
          onChanged={() => {
            close();
            reload();
          }}
          onClose={close}
        />
      )}
      {open?.act === "rotate" && (
        <RotateDialog accountId={account?.id} token={open.token} onMade={show} onClose={close} />
      )}
      {open?.act === "revoke" && (
        <RevokeDialog
          token={open.token}
          revoke={() => tokensService.of(account?.id).revoke(open.token.id)}
          onRevoked={reload}
          onClose={close}
        />
      )}
      {made && <SecretDialog token={made} onClose={() => setMade(undefined)} />}
    </section>
  );
}
