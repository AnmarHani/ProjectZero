// SPDX-License-Identifier: AGPL-3.0-only

import {
  Dialog,
  DialogBody,
  DialogContent,
  DialogDescription,
  DialogHeader,
  DialogHeading,
  DialogMain,
  DialogTitle,
} from "@makeplane/propel/components/dialog";
import { useTranslation } from "@plane/i18n";
import { useBrand } from "@plane/utils";

type Props = { isOpen: boolean; onClose: () => void };

/** The licence asks that everyone who uses the product is told what it is built on and where its source code is. */
export function AboutDialog({ isOpen, onClose }: Props) {
  const { t } = useTranslation();
  const { product_name, app_version, source_url } = useBrand();

  return (
    <Dialog open={isOpen} onOpenChange={(open) => !open && onClose()}>
      <DialogContent size="sm">
        <DialogMain>
          <DialogHeader>
            <DialogHeading>
              <DialogTitle>{t("od-branding:about_dialog.title", { product: product_name })}</DialogTitle>
              {/* The name is a value, because a "Plane" in our texts becomes the name of the product. */}
              <DialogDescription>{t("od-branding:about_dialog.based_on", { project: "Plane" })}</DialogDescription>
            </DialogHeading>
          </DialogHeader>
          <DialogBody>
            <dl className="grid grid-cols-[auto_1fr] gap-x-6 gap-y-2 pb-4 text-body-xs-regular">
              {app_version && (
                <>
                  <dt className="text-tertiary">{t("version")}</dt>
                  <dd>
                    <bdi>{app_version}</bdi>
                  </dd>
                </>
              )}
              <dt className="text-tertiary">{t("od-branding:about_dialog.licence")}</dt>
              <dd>
                <bdi>GNU Affero General Public License 3.0</bdi>
              </dd>
              <dt className="text-tertiary">{t("od-branding:about_dialog.source")}</dt>
              <dd className="min-w-0">
                {source_url ? (
                  <a
                    href={source_url}
                    target="_blank"
                    rel="noreferrer"
                    dir="ltr"
                    className="break-all text-link-primary underline"
                  >
                    {source_url}
                  </a>
                ) : (
                  t("od-branding:about_dialog.ask")
                )}
              </dd>
            </dl>
          </DialogBody>
        </DialogMain>
      </DialogContent>
    </Dialog>
  );
}
