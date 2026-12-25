// SPDX-License-Identifier: AGPL-3.0-only

import { useDeferredValue, useEffect, useId, useRef, useState } from "react";
import useSWR from "swr";
import { CloseOutline, FileOutline, SearchOutline, UploadOutline, UserOutline } from "@makeplane/propel/icons";
import { useTranslation } from "@plane/i18n";
import { cn } from "@plane/utils";
import type { TPzError } from "@/projectzero/services/pz-api.service";
import type { TFieldProps } from "./answer-field";

/** What needs the server while somebody answers. The preview of the editor has none of it. */
export type TRemote = {
  upload?: (question: string, file: File) => Promise<{ id: string; name: string }>;
  /** The names of files that are there already, and of the person that was chosen. */
  names: Record<string, string>;
  onName: (id: string, name: string) => void;
  findPeople?: (query: string) => Promise<{ id: string; name: string }[]>;
  mostBytes?: number;
};

const ACCEPT: Record<string, string> = {
  images: "image/*",
  documents: ".pdf,.doc,.docx,.xls,.xlsx,.ppt,.pptx,.odt,.ods,.odp,.rtf,.txt,.csv,.md",
};

export function FileField({ item, value, onChange, labelledBy, describedBy, isWrong, remote }: TFieldProps) {
  const { t } = useTranslation();
  const input = useRef<HTMLInputElement>(null);
  const ids = (value as string[] | undefined) ?? [];
  // Several uploads end one after the other, and each adds to what is there by then.
  const latest = useRef(ids);
  latest.current = ids;
  const [waiting, setWaiting] = useState<string[]>([]);
  const [error, setError] = useState<string>();
  const [isOver, setIsOver] = useState(false);
  const room = (item.most ?? 1) - ids.length - waiting.length;

  const add = async (files: File[]) => {
    setError(undefined);
    const taken = files.slice(0, Math.max(0, room));
    if (taken.length < files.length) setError(t("pz-questionnaires:answer.most_files", { count: item.most ?? 1 }));
    setWaiting((before) => [...before, ...taken.map(({ name }) => name)]);
    await Promise.all(
      taken.map(async (file) => {
        try {
          const saved = await remote.upload?.(item.id, file);
          if (saved) {
            remote.onName(saved.id, saved.name);
            latest.current = [...latest.current, saved.id];
            onChange(latest.current);
          }
        } catch (refusal) {
          setError((refusal as TPzError).message || t("pz-questionnaires:answer.not_uploaded", { name: file.name }));
        }
        setWaiting((before) => before.filter((_, at) => at !== before.indexOf(file.name)));
      })
    );
  };
  const drop = (id: string) => {
    const next = ids.filter((each) => each !== id);
    onChange(next.length ? next : undefined);
  };

  return (
    <div role="group" aria-labelledby={labelledBy} aria-describedby={describedBy} className="flex flex-col gap-2">
      {ids.map((id) => (
        <div key={id} className="flex min-h-12 items-center gap-3 rounded-lg border-2 border-subtle px-4 py-2">
          <FileOutline aria-hidden className="size-5 shrink-0 text-tertiary" />
          <bdi className="min-w-0 flex-1 truncate text-body-md-regular text-primary">{remote.names[id]}</bdi>
          <button
            type="button"
            aria-label={t("pz-questionnaires:answer.remove", { name: remote.names[id] ?? "" })}
            className="-me-2 grid size-10 cursor-pointer place-items-center rounded-md text-tertiary outline-none hover:text-primary focus-visible:ring-2 focus-visible:ring-accent-strong"
            onClick={() => drop(id)}
          >
            <CloseOutline aria-hidden className="size-5" />
          </button>
        </div>
      ))}
      {waiting.map((name, at) => (
        <p
          // oxlint-disable-next-line react/no-array-index-key -- two files may have the same name
          key={`${name}${at}`}
          role="status"
          className="flex min-h-12 animate-pulse items-center rounded-lg border-2 border-subtle px-4 text-body-md-regular text-tertiary motion-reduce:animate-none"
        >
          {t("pz-questionnaires:answer.uploading", { name })}
        </p>
      ))}
      {room > 0 && (
        <button
          type="button"
          className={cn(
            "flex min-h-24 w-full cursor-pointer flex-col items-center justify-center gap-1 rounded-lg border-2 border-dashed px-4 py-3 text-body-md-regular text-secondary outline-none focus-visible:ring-2 focus-visible:ring-accent-strong focus-visible:ring-offset-2",
            isOver ? "border-accent-strong bg-accent-subtle" : isWrong ? "border-danger-strong" : "border-strong"
          )}
          onClick={() => input.current?.click()}
          onDragOver={(event) => {
            event.preventDefault();
            setIsOver(true);
          }}
          onDragLeave={() => setIsOver(false)}
          onDrop={(event) => {
            event.preventDefault();
            setIsOver(false);
            void add([...event.dataTransfer.files]);
          }}
        >
          <UploadOutline aria-hidden className="size-6 text-tertiary" />
          <span className="font-medium text-primary">
            {t("pz-questionnaires:answer.add_file", { count: item.most ?? 1 })}
          </span>
          <span className="text-body-xs-regular text-tertiary">
            {t(`pz-questionnaires:answer.kinds.${item.kinds ?? "any"}`, {
              size: Math.floor((remote.mostBytes ?? 5 * 1024 * 1024) / 1024 / 1024),
            })}
          </span>
        </button>
      )}
      <input
        ref={input}
        type="file"
        hidden
        multiple={(item.most ?? 1) > 1}
        accept={ACCEPT[item.kinds ?? "any"]}
        onChange={({ target }) => {
          void add([...(target.files ?? [])]);
          target.value = "";
        }}
      />
      {error && (
        <p role="alert" className="text-body-sm-regular text-danger-primary">
          {error}
        </p>
      )}
    </div>
  );
}

export function PersonField({ item, value, onChange, onNext, labelledBy, describedBy, isWrong, remote }: TFieldProps) {
  const { t } = useTranslation();
  const list = useId();
  const [query, setQuery] = useState("");
  const [isOpen, setIsOpen] = useState(false);
  const [active, setActive] = useState(0);
  const asked = useDeferredValue(query.trim());
  const { data, isLoading } = useSWR(
    remote.findPeople && isOpen ? ["pz-form-people", asked] : null,
    () => remote.findPeople?.(asked),
    { keepPreviousData: true, revalidateOnFocus: false }
  );
  const people = (data ?? []).slice(0, 8);
  const chosen = value as string | undefined;
  const { onName } = remote;
  useEffect(() => setActive(0), [asked]);

  const choose = (person: { id: string; name: string }) => {
    onName(person.id, person.name);
    onChange(person.id);
    setIsOpen(false);
    setQuery("");
    onNext?.(true);
  };

  if (chosen)
    return (
      <div className="flex min-h-12 items-center gap-3 rounded-lg border-2 border-accent-strong bg-accent-subtle px-4 py-2">
        <UserOutline aria-hidden className="size-5 shrink-0 text-accent-primary" />
        <bdi className="min-w-0 flex-1 truncate text-body-md-medium text-primary">{remote.names[chosen]}</bdi>
        <button
          type="button"
          aria-label={t("pz-questionnaires:answer.remove", { name: remote.names[chosen] ?? "" })}
          className="-me-2 grid size-10 cursor-pointer place-items-center rounded-md text-secondary outline-none hover:text-primary focus-visible:ring-2 focus-visible:ring-accent-strong"
          onClick={() => onChange(undefined)}
        >
          <CloseOutline aria-hidden className="size-5" />
        </button>
      </div>
    );
  return (
    <div
      className="relative"
      onBlur={(event) => !event.currentTarget.contains(event.relatedTarget) && setIsOpen(false)}
    >
      <SearchOutline
        aria-hidden
        className="pointer-events-none absolute inset-y-0 start-4 my-auto size-5 text-tertiary"
      />
      <input
        type="text"
        role="combobox"
        aria-expanded={isOpen}
        aria-controls={list}
        aria-activedescendant={isOpen && people[active] ? `${list}-${active}` : undefined}
        aria-autocomplete="list"
        aria-labelledby={labelledBy}
        aria-describedby={describedBy}
        aria-invalid={isWrong}
        aria-required={item.required}
        autoComplete="off"
        className={cn(
          "min-h-12 w-full rounded-lg border-2 bg-surface-1 ps-12 pe-4 text-body-md-regular text-primary outline-none placeholder:text-placeholder focus:border-accent-strong",
          isWrong ? "border-danger-strong" : "border-subtle hover:border-strong"
        )}
        placeholder={t("pz-questionnaires:answer.find_person")}
        value={query}
        onFocus={() => setIsOpen(true)}
        onChange={(event) => {
          setQuery(event.target.value);
          setIsOpen(true);
        }}
        onKeyDown={(event) => {
          if (event.key === "Escape") setIsOpen(false);
          if (event.key === "ArrowDown" || event.key === "ArrowUp") {
            event.preventDefault();
            setIsOpen(true);
            const step = event.key === "ArrowDown" ? 1 : -1;
            setActive((at) => (people.length ? (at + step + people.length) % people.length : 0));
          }
          if (event.key === "Enter") {
            event.preventDefault();
            if (isOpen && people[active]) choose(people[active]);
          }
        }}
      />
      {isOpen && remote.findPeople && (
        <ul
          id={list}
          role="listbox"
          aria-labelledby={labelledBy}
          className="absolute inset-x-0 top-full z-20 mt-1 max-h-80 overflow-y-auto rounded-lg border border-subtle bg-surface-1 p-1 shadow-raised-200"
        >
          {people.map((person, at) => (
            // oxlint-disable-next-line jsx-a11y/click-events-have-key-events -- the field above has the keys
            <li
              key={person.id}
              id={`${list}-${at}`}
              role="option"
              aria-selected={at === active}
              className={cn(
                "flex min-h-11 cursor-pointer items-center rounded-md px-3 text-body-md-regular text-primary",
                at === active && "bg-layer-transparent-hover"
              )}
              onPointerEnter={() => setActive(at)}
              // Before the field loses the focus, which would close the list.
              onPointerDown={(event) => event.preventDefault()}
              onClick={() => choose(person)}
            >
              <bdi>{person.name}</bdi>
            </li>
          ))}
          {!people.length && (
            <li role="presentation" className="px-3 py-2.5 text-body-sm-regular text-tertiary">
              {t(isLoading ? "pz-questionnaires:answer.searching" : "pz-questionnaires:answer.nobody")}
            </li>
          )}
        </ul>
      )}
    </div>
  );
}
