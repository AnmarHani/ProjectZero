# Our web code

Plane's pages import from here through `@/orgdesk/...`. Everything we add lives in this folder; Plane's own files get only small, marked changes.

| Folder                  | Holds                                                                         |
| ----------------------- | ----------------------------------------------------------------------------- |
| `components/<feature>/` | Components, one folder per feature                                            |
| `store/`                | MobX stores                                                                   |
| `services/`             | API calls. Extend `OdApiService`                                              |
| `i18n/en/`, `i18n/ar/`  | Texts, one `<feature>.json` per feature, with the same keys in both languages |
| `styles/`               | Our stylesheet                                                                |

Our pages are listed in `app/(orgdesk)/routes.ts`.

## Rules

- **Change a Plane file only with a marker and a row in `docs/PATCHES.md`.** Run `python3 scripts/orgdesk/check_patches.py` before you commit.
- **Use Plane's components first**: `@plane/propel`, `@plane/ui` and its layouts.
- **Use logical classes only**, such as `ms-2`, `pe-4`, `text-start` and `start-0`. Classes such as `ml-2` or `left-0` break right-to-left pages. `python3 scripts/orgdesk/check_logical_classes.py` finds them.
- **Put every text a person sees in `i18n/`**, in English and Arabic. `i18n/en/people.json` with `{ "title": … }` is shown by `t("od-people:title")`.
- **Read our stores with `useOrgdesk()`**, for example `useOrgdesk().brand.productName`.
