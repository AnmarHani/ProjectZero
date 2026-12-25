# Our web code

Plane's pages import from here through `@/projectzero/...`. Everything we add lives in this folder; Plane's own files get only small, marked changes.

| Folder                  | Holds                                                                         |
| ----------------------- | ----------------------------------------------------------------------------- |
| `components/<feature>/` | Components, one folder per feature                                            |
| `store/`                | MobX stores                                                                   |
| `services/`             | API calls. Extend `PzApiService`                                              |
| `i18n/en/`, `i18n/ar/`  | Texts, one `<feature>.json` per feature, with the same keys in both languages |
| `styles/`               | Our stylesheet                                                                |

Our pages are listed in `app/(projectzero)/routes.ts`.

## Rules

- **Change a Plane file only with a marker and a row in `scripts/projectzero/PATCHES.md`.** Run `python3 scripts/projectzero/check_patches.py` before you commit.
- **Use Plane's components first**: `@plane/propel`, `@plane/ui` and its layouts.
- **Use logical classes only**, such as `ms-2`, `pe-4`, `text-start` and `start-0`. Classes such as `ml-2` or `left-0` break right-to-left pages. `python3 scripts/projectzero/check_logical_classes.py` finds them.
- **Put every text a person sees in `i18n/`**, in English and Arabic. `i18n/en/people.json` with `{ "title": … }` is shown by `t("pz-people:title")`. The English texts that stand in Plane's own components are translated by `packages/i18n/src/projectzero/literals`.
- **Read our stores with `useProjectZero()`**, for example `useProjectZero().brand.productName`.
- **Show how something works with a drawing from `pictures/drawings.tsx`.** Each has one amber piece that moves while it is seen, and stands finished for whoever wants less motion.
- **A recording of the screen is a `HelpClip`.** Put six files into `apps/web/public/help/` for each language: `<name>-en-light`, `<name>-en-dark` and so on, as `.webm`, `.mp4` and `.webp` for the first picture. Then name the clip as `"clip": "<name>"` in the help catalogue on the server. It takes the place of the drawing.
