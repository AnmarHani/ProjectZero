// SPDX-License-Identifier: AGPL-3.0-only

import { useState } from "react";
import { observer } from "mobx-react";
import {
  Autocomplete,
  AutocompleteContent,
  AutocompleteEmpty,
  AutocompleteInputGroup,
  AutocompleteItem,
  AutocompleteList,
  useFilter,
} from "@makeplane/propel/components/autocomplete";
import { Button } from "@makeplane/propel/components/button";
import { Icon } from "@makeplane/propel/components/icon";
import { TextButton } from "@makeplane/propel/components/text-button";
import { SearchOutline } from "@makeplane/propel/icons";
import { Row } from "@plane/blocks/layout";
import { useTranslation } from "@plane/i18n";
import { useUser } from "@/hooks/store/user";
import { openNewRequest } from "@/projectzero/components/requests/new-request/open";
import { useRequestTypes } from "@/projectzero/components/requests/new-request/use-request-types";
import { RequestTypeIcon } from "@/projectzero/components/requests/type-icon";
import { isolated, label } from "@/projectzero/i18n/label";
import { Panel } from "../panel";

const SHORTCUTS = 3;

/** Finds a request type by its name or department, in either language, and opens the New request window on it. */
export const WhatDoYouNeed = observer(function WhatDoYouNeed() {
  const { t, currentLocale } = useTranslation();
  const { data: currentUser } = useUser();
  const { data: departments } = useRequestTypes();
  const [query, setQuery] = useState("");
  const { contains } = useFilter({ locale: currentLocale, sensitivity: "base" });

  const types = (departments ?? []).flatMap(({ department, types: ofDepartment }) =>
    ofDepartment.map(({ id, name, icon }) => ({
      id,
      type: { id, icon, label: label(name, currentLocale) },
      department: label(department.name, currentLocale),
      words: [name.en, name.ar, department.name.en, department.name.ar].join(" "),
    }))
  );
  if (departments && types.length === 0) return null;

  const name = currentUser?.first_name;
  return (
    <Panel
      title={name ? t("pz-your-work:need.title", { name: isolated(name) }) : t("pz-your-work:need.title_without_name")}
    >
      <Row className="flex flex-col gap-3 py-4">
        <Autocomplete
          items={types}
          value={query}
          // Choosing one opens the window, so its name need not stay behind.
          onValueChange={(value, { reason }) => setQuery(reason === "item-press" ? "" : value)}
          itemToStringValue={({ type }) => type.label}
          filter={({ words }, typed) => contains(words, typed)}
          autoHighlight
          openOnInputClick
        >
          <AutocompleteInputGroup
            size="md"
            icon={<Icon icon={SearchOutline} />}
            aria-label={t("pz-new-request:search_types")}
            placeholder={t("pz-new-request:search_types")}
          />
          <AutocompleteContent>
            <AutocompleteEmpty>{t("pz-new-request:nothing_found", { query })}</AutocompleteEmpty>
            <AutocompleteList>
              {({ id, type, department }: (typeof types)[number]) => (
                <AutocompleteItem
                  key={id}
                  size="md"
                  value={types.find((each) => each.id === id)}
                  onClick={() => openNewRequest({ typeId: id })}
                >
                  <RequestTypeIcon type={type} size={14} />
                  <bdi className="min-w-0 flex-1 truncate">{type.label}</bdi>
                  <bdi className="shrink-0 text-caption-md-regular text-tertiary">{department}</bdi>
                </AutocompleteItem>
              )}
            </AutocompleteList>
          </AutocompleteContent>
        </Autocomplete>
        <div className="flex flex-wrap items-center gap-2">
          {types.slice(0, SHORTCUTS).map(({ id, type }) => (
            <Button
              key={id}
              variant="secondary"
              size="sm"
              stretch="auto"
              icon={<RequestTypeIcon type={type} size={14} />}
              label={type.label}
              onClick={() => openNewRequest({ typeId: id })}
            />
          ))}
          {types.length > SHORTCUTS && (
            <TextButton
              variant="secondary"
              size="md"
              label={t("pz-your-work:need.all")}
              onClick={() => openNewRequest()}
            />
          )}
        </div>
      </Row>
    </Panel>
  );
});
