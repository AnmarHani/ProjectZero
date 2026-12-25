// SPDX-License-Identifier: AGPL-3.0-only

import { useTranslation } from "@plane/i18n";
import { useBrand } from "@plane/utils";
import { withDots } from "./code";

const AMBER = "#f6bc52";

/** Where the code is: the log of the server. It fills in as the code is typed. Always from left to right. */
export function TerminalPicture({ code }: { code: string }) {
  const { t } = useTranslation();
  return (
    <div role="img" aria-label={t("pz-setup:first.terminal")} className="w-full max-w-md" dir="ltr">
      <div className="overflow-hidden rounded-lg bg-[#0d1f20] text-white shadow-raised-300">
        <div className="flex gap-1.5 px-4 py-3">
          {["opacity-30", "opacity-30", "opacity-30"].map((tone, dot) => (
            // oxlint-disable-next-line react/no-array-index-key
            <span key={dot} className={`size-2.5 rounded-full bg-white ${tone}`} />
          ))}
        </div>
        <div className="flex flex-col gap-3 px-5 pt-1 pb-6 font-code text-body-xs-regular">
          <p>
            <span className="opacity-50">$ </span>docker compose logs api
          </p>
          <div className="flex flex-col gap-3 rounded-md border border-white/20 p-4">
            <p className="opacity-70">This server is new. Open this address:</p>
            <p className="truncate">{window.location.origin}</p>
            <p className="opacity-70">and enter this setup code:</p>
            <p
              className="w-fit rounded px-2.5 py-1 text-body-md-semibold text-[#0d1f20]"
              style={{ backgroundColor: AMBER }}
            >
              {withDots(code)}
            </p>
          </div>
        </div>
      </div>
    </div>
  );
}

const initials = (first: string, last: string) => `${first.trim()[0] ?? ""}${last.trim()[0] ?? ""}`.toUpperCase();

/** The app of an organization that is being named. */
export function NamedAppPicture({ organization, first, last }: { organization: string; first: string; last: string }) {
  const { t } = useTranslation();
  const { product_name } = useBrand();
  const name = organization.trim();
  return (
    <div role="img" aria-label={t("pz-setup:first.app")} className="w-full max-w-md">
      <div className="flex h-72 overflow-hidden rounded-lg bg-surface-1 text-primary shadow-raised-300">
        <div className="flex w-2/5 flex-col gap-3 border-e border-subtle bg-layer-1 p-4">
          <div className="flex items-center gap-2">
            <span
              key={name[0]}
              className="pz-arrive grid size-7 shrink-0 place-items-center rounded-md bg-accent-primary text-body-xs-semibold text-on-color"
            >
              {name[0]?.toUpperCase() ?? "0"}
            </span>
            <span className={`truncate text-body-xs-semibold ${name ? "" : "text-placeholder"}`}>
              {name || t("pz-setup:first.organization_example")}
            </span>
          </div>
          {["w-3/4", "w-1/2", "w-2/3", "w-3/5"].map((width) => (
            <span key={width} className={`h-2 rounded-full bg-layer-3 ${width}`} />
          ))}
        </div>
        <div className="flex min-w-0 flex-1 flex-col gap-4 p-5">
          <span
            key={initials(first, last)}
            className="pz-arrive grid size-9 shrink-0 place-items-center self-end rounded-full text-body-xs-semibold text-[#3d2b06]"
            style={{ backgroundColor: AMBER }}
          >
            {initials(first, last)}
          </span>
          <p className="truncate text-h5-semibold">
            {first.trim() ? t("pz-setup:first.hello", { name: first.trim() }) : product_name}
          </p>
          {["w-full", "w-5/6", "w-2/3"].map((width) => (
            <span key={width} className={`h-9 rounded-md border border-subtle bg-layer-2 ${width}`} />
          ))}
        </div>
      </div>
    </div>
  );
}
