---
name: design-ui
description: Interface design for the internal project management and request platform, as an extension of Plane's own pages
project: ClickUp
type: design
status: proposed
version: 2.1
---

# Interface design

This document decides how the product looks, reads and behaves. Version 2.0 replaces the navigation of version 1.0. The owner's decision is NFR-15: every feature extends Plane's pages, navigation and components, a new page or component exists only where nothing in Plane fits, and nothing is built twice.

Version 2.1 follows the structure the owner confirmed on 2026-12-17, drawn in [mockups/structure.html](mockups/structure.html): section 3, the changed rows of section 5, 8.1, 8.3 to 8.5, 8.10 and the new screens 8.26 to 8.32. Those sections point at that picture and say only what it cannot show.

Architecture and data are in [design.md](design.md). The way the product sounds is in [voice.md](voice.md). Pictures of the design, made from the running app, are in [mockups/integrated.html](mockups/integrated.html).

Paths are relative to the repository root. `C/` means `apps/web/components/`. `W/` means `apps/web/app/(all)/[workspaceSlug]/`. `propel` means the published package `@makeplane/propel` 0.9.7. Its token file is `node_modules/@makeplane/propel/dist/styles/variables.css`, cited as `variables.css`. New web code goes in `apps/web/orgdesk/`, as `design.md` section 4 decides.

## 1. Design direction

The product is Plane. A person who knows Plane finds every page where it was. A person who has never seen Plane sees one product, not Plane with a second product beside it.

The subject is office paperwork: a request leaves a desk, collects signatures in order, and comes back done. What an employee wants to know is where their request is on that path. So the design has one element of its own, the approval route, and it is placed inside Plane's work item page. Everything around it is Plane's.

```
DESIGN SYSTEM — "Plane, extended"                      target: internal work and request platform
  Pattern/layout : Plane's shell unchanged: top bar, one sidebar, main area, peek view, item page.
                   why: NFR-15; one product, cheap upstream merges, nothing to learn twice
  Style          : Plane's own (propel 0.9.7). No second card kit, radius scale or icon set.
  Colors         : primary: derived from the admin's colour (default seed #0B6B6B) · Plane's surfaces and text
                   semantic and status colours: Plane's label families · WCAG AA checked, section 2
  Typography     : Inter Variable (Latin) / IBM Plex Sans Arabic (Arabic)   scale: Plane's, Arabic one step larger
  Effects        : Plane's shadows and 150 to 250 ms motion. Nothing added.
  Avoid          : a second navigation · pages that repeat a Plane page · status by colour alone · promotions of Plane
  Signature      : the approval route, shown in the item page, the peek view and the New work item window
```

**Rejected: version 1.0, "Routing slip" with its own areas.** It added an app rail, a portal page, a My approvals page and a My work page. The owner saw it and asked for the features to be part of Plane's pages. It also built three things Plane already has: a list beside a detail (Plane's peek view), a page of my things (Your work) and a create page (the New work item window).

**Rejected: put requests into Plane's Intake.** Intake is one free-text box per project with one accept or decline step, and every project member reads every item. Requests need forms, several approval steps and per-request readers (FR-04.6, FR-09, FR-12). Section 10 says what happens to Intake.

**Rules that keep the product one product.**

1. A feature first looks for a Plane page of the same kind. A list of things goes into Plane's list layout. A thing with a status opens in Plane's item page and peek view. Settings go into Plane's settings pages. Numbers go into Analytics. Things that are mine go into Your work.
2. A new tab, section, chip or row is made from Plane's own component for it. Section 6 names the few components Plane does not have.
3. No page repeats another. If two places could show the same rows, one of them links to the other.
4. Nothing on screen advertises Plane or links to its sites (FR-01.6, section 7).
5. Additions use Plane's colour, type and spacing variables only, so dark mode and the brand colour apply without extra work.

**Where the design is ours.** Five things have no equivalent in Plane, and the character of the product is spent there.

| Element             | Where it appears                                                           | What makes it ours                                                                                                                |
| ------------------- | -------------------------------------------------------------------------- | --------------------------------------------------------------------------------------------------------------------------------- |
| Approval route      | Item page, peek view, New work item window                                 | A path with a status sentence that names who has the request now                                                                  |
| Decision bar        | Item page and peek view, for the approver                                  | Three decisions that stay in reach while the request is read                                                                      |
| "Who can read this" | Item page, New work item window                                            | The readers by name or role, before sending and after                                                                             |
| Dashboards          | A tab in Analytics                                                         | Fixed chart colours that do not follow the brand, direct labels, and a plain note when totals cover only what the person can open |
| The assistant       | A button in the bottom corner, its panel and the confirmation window (9.4) | A list of exact actions that the person checks, corrects and confirms. Nothing is done before that                                |

Sign-in keeps the brand band from version 1.0, and PDF reports keep their cover. Both are in section 8.

## 2. Tokens

All values are propel's unless marked new. Contrast ratios were calculated with the WCAG 2 formula from the token values converted from OKLCH to sRGB. They were not measured in a browser.

### 2.1 Neutral and semantic colour roles

| Role                               | Tailwind class         | Token                                | Light     | Dark      | Lowest contrast, light / dark       |
| ---------------------------------- | ---------------------- | ------------------------------------ | --------- | --------- | ----------------------------------- |
| App background                     | `bg-canvas`            | `--bg-canvas`                        | `#F2F2F3` | `#0F0F10` | n/a                                 |
| Page surface                       | `bg-surface-1`         | `--bg-surface-1`                     | `#FFFFFF` | `#141415` | n/a                                 |
| Card, group header                 | `bg-layer-1`           | `--bg-layer-1`                       | `#F9F9F9` | `#181A1B` | n/a                                 |
| Hover on a card                    | `bg-layer-1-hover`     | `--bg-layer-1-hover`                 | `#F2F2F3` | `#1D1F20` | n/a                                 |
| Main text                          | `text-primary`         | `--txt-primary`                      | `#0F0F10` | `#E4E6E7` | 17.1 on canvas / 14.7 on surface    |
| Secondary text                     | `text-secondary`       | `--txt-secondary`                    | `#313435` | `#CACDCE` | 11.9 / 10.9 on layer-1              |
| Labels, metadata                   | `text-tertiary`        | `--txt-tertiary`                     | `#494D50` | `#AFB3B6` | 7.6 / 7.8 on hover                  |
| Placeholder                        | `text-placeholder`     | `--txt-placeholder`                  | `#5D6265` | `#959A9D` | 5.9 / 6.1 on layer-1                |
| Disabled text                      | `text-disabled`        | `--txt-disabled`                     | `#767C7F` | `#7A8185` | 4.2 / 4.7 (disabled text is exempt) |
| Divider                            | `border-subtle`        | `--border-subtle`                    | `#EAEBEC` | `#222425` | 1.2 (decoration only)               |
| **Field and control border (new)** | `border-control`       | `--border-control` = `--neutral-800` | `#767C7F` | `#7A8185` | 4.2 / 4.7 on surface                |
| Success text                       | `text-success-primary` | `--txt-success-primary`              | `#25743B` | `#6CD088` | 5.1 / 7.0 on its subtle background  |
| Warning text                       | `text-warning-primary` | `--txt-warning-primary`              | `#973C00` | `#FE9A00` | 6.4 / 6.5 on its subtle background  |
| Danger text                        | `text-danger-primary`  | `--txt-danger-primary`               | `#A5261D` | `#EEA5A0` | 6.2 / 8.4 on its subtle background  |
| Info text                          | `text-info-primary`    | `--txt-info-primary`                 | `#1447E6` | `#8EC5FF` | 6.3 / 9.2 on its subtle background  |
| Danger button                      | `bg-danger-primary`    | `--bg-danger-primary`                | `#BF2C22` | `#DB3E33` | white text 5.8 / 4.2                |

Three findings from the check shape the rules for new screens.

- Plane's field borders reach only 1.2 to 1.6 to 1. New screens draw every input, select and outlined button with `--border-control`, which passes the 3 to 1 rule for controls.
- White text on Plane's dark accent button is 3.3 to 1 (`variables.css:498` with `:592`). Section 2.2 replaces the accent values in both themes, which fixes this on Plane's own screens too.
- White text on the success fill is 3.9 (light) and 2.8 (dark), and on the dark danger fill 4.2. New screens never put text on a success fill. In the dark theme they use the danger-outline button, never the filled one.

### 2.2 Brand colour: one colour in, checked tokens out

An org admin stores one colour, the **seed** (FR-01.1). propel already supports a brand ramp driven by one colour (`variables.css:788-801` and `:821-834`), and Plane has a per-person version of it (`packages/utils/src/theme/theme-application.ts:94`). That code picks white or black text by a luminance threshold of 0.5 (`theme-application.ts:41`), which allows contrast as low as 1.9 to 1, and it leaves Plane's dark-theme button at 3.3 to 1, so we do not reuse it. The web app still fetches the brand before first paint, as `design.md` section 11.3 describes, but passes the seed to our own function, `applyBrand` in `apps/web/orgdesk/`, which sets the tokens below on the root element for both themes. The server runs the same calculation for the warning. The mockup contains a working version of the function. No Plane file changes beyond the one call site.

Work in OKLCH. Let the seed be `(L, C, H)`. A shade keeps `H` and `C` and changes `L`; if a shade falls outside sRGB, reduce `C` until it fits.

| Role                                             | Tokens set                                                                                          | Light theme                                                                                        | Dark theme                                                                                       | Guaranteed                                                      |
| ------------------------------------------------ | --------------------------------------------------------------------------------------------------- | -------------------------------------------------------------------------------------------------- | ------------------------------------------------------------------------------------------------ | --------------------------------------------------------------- |
| Fill: primary button, selected marker, done stop | `--bg-accent-primary`, `--brand-default`, `--border-accent-strong`                                  | The seed if it has 4.5 to 1 against `#F2F2F3`; otherwise lower `L` in steps of 0.005 until it does | The lightest shade on which `#FAFAFA` text has 4.6 to 1                                          | Button text at least 4.5; fill against any surface at least 3.3 |
| Fill, hover and pressed                          | `--bg-accent-primary-hover`, `-active`                                                              | `L − 0.06`, `L − 0.12` (lighter by 0.22 and 0.30 when `L` is under 0.2)                            | `L − 0.02`, `L − 0.05`                                                                           | Button text at least 4.9                                        |
| Accent text, links, accent icons, focus ring     | `--txt-accent-primary`, `--txt-accent-secondary`, `--txt-link-primary`, `--txt-icon-accent-primary` | Fill with `L − 0.06`                                                                               | Raise `L` from the fill until 4.5 to 1 against `#222425` and against the subtle hover background | At least 4.5 on every surface and on the subtle background      |
| Subtle background: selected row, note            | `--bg-accent-subtle`, `--brand-200`                                                                 | `L 0.97`, `C × 0.14`                                                                               | `L 0.25`, `C′ × 0.36`                                                                            | Text roles above stay at least 4.5 on it                        |
| Subtle hover                                     | `--bg-accent-subtle-hover`, `--brand-300`                                                           | `L 0.943`, `C × 0.29`                                                                              | `L 0.30`, `C′ × 0.45`                                                                            | Same                                                            |
| Subtle border                                    | `--border-accent-subtle`                                                                            | `L 0.90`, `C × 0.5`                                                                                | `L 0.40`, `C′ × 0.6`                                                                             | Decoration only                                                 |

`C′` is `C` capped at 0.13. `--txt-on-color` stays white, because Plane also uses it on danger fills. propel's primary button takes its text from `--txt-inverse`, which is near black in the dark theme (3.9 to 1 on the default fill). On anything with the fill as its background our style sheet points it to `--txt-on-color`.

Checked results for five seeds:

| Seed                            | Light fill, white text                    | Light accent text on white / on subtle | Dark fill, text on it / fill on surface | Dark accent text on surface / on `#222425` / on subtle |
| ------------------------------- | ----------------------------------------- | -------------------------------------- | --------------------------------------- | ------------------------------------------------------ |
| `#0B6B6B` ink teal, the default | `#0B6B6B` 6.3                             | `#005959` 8.2 / 7.5                    | `#287D7D` 4.7 / 3.8                     | `#51A2A1` 6.2 / 5.2 / 5.3                              |
| `#006399` Plane's blue          | `#006399` 6.5                             | `#00527F` 8.4 / 7.7                    | `#2376AE` 4.7 / 3.8                     | `#4E9DD7` 6.3 / 5.3 / 5.4                              |
| `#7A1F3D` maroon                | `#7A1F3D` 10.0                            | `#67082E` 12.7 / 11.6                  | `#B2526C` 4.7 / 3.8                     | `#D8758D` 6.0 / 5.1 / 5.3                              |
| `#0B1F4B` navy                  | `#0B1F4B` 16.0                            | `#020F3A` 18.6 / 17.0                  | `#5872A6` 4.6 / 3.8                     | `#7A95CB` 6.1 / 5.2 / 5.3                              |
| `#F5B400` amber, too light      | `#906800` 5.0 (the seed itself gives 1.8) | `#7A5800` 6.5 / 6.0                    | `#946B00` 4.6 / 3.8                     | `#BF8B00` 6.1 / 5.1 / 5.3                              |

The pressed state of the dark fill drops to 2.7 to 1 against a raised card. It lasts as long as the press and the label stays above 5 to 1.

**The warning (FR-01.4).** When the seed has less than 4.5 to 1 against `#F2F2F3`, the Branding page says so and names the nearest readable shade, which is the light fill from the table. The admin can take that shade as the new main colour or keep their own. If they keep it, buttons and links still use the readable shade. The exact colour then appears only where no small text depends on it: the band on the sign-in page, the header bar of emails and the cover band of PDFs. Text on those bands is white or `#0F0F10`, whichever has more contrast; one of the two always reaches 4.5.

**Rules that follow.** The default seed is `#0B6B6B`, so an unbranded install does not look like Plane. Plane's per-person "custom" theme is hidden, because it would override the organization's colour and its guarantee; people still choose light, dark, the two high-contrast themes or the system setting (`apps/web/app/root.tsx:76`). The main colour never carries a status, because any hue an admin picks collides with one of success, warning, danger or info.

### 2.3 Status colour families

On screen a status is Plane's own chip: the icon takes the family's icon colour (`--label-<family>-icon`) and the words stay in the neutral text colour, so the icon carries the colour and the words carry the meaning. Emails and PDFs, which have no chips, use propel's `Badge` variants below. Every pair passes in both themes.

| Family  | `Badge` variant | Light text on background    | Dark text on background     |
| ------- | --------------- | --------------------------- | --------------------------- |
| Grey    | `grey`          | `#525252` on `#EDEDED`, 6.7 | `#B3B3B3` on `#383838`, 5.6 |
| Yellow  | `yellow`        | `#65490B` on `#F8E6BF`, 6.8 | `#E9B035` on `#402E07`, 6.7 |
| Orange  | `orange`        | `#A34400` on `#FFF0E5`, 5.6 | `#FFA666` on `#471E00`, 7.5 |
| Indigo  | `indigo`        | `#1A4EB7` on `#E4ECFB`, 6.3 | `#799FEC` on `#0E2A62`, 5.2 |
| Emerald | `emerald`       | `#25743B` on `#E4F6E9`, 5.1 | `#6CD088` on `#11361C`, 7.0 |
| Crimson | `crimson`       | `#A5261D` on `#FBEAE9`, 6.2 | `#E8847D` on `#5F1611`, 5.0 |

### 2.4 Chart colours (new tokens)

Charts do not use the main colour. They use eight fixed series colours, assigned in order and never cycled: `--chart-1` to `--chart-8`.

|       | 1         | 2         | 3         | 4         | 5         | 6         | 7         | 8         |
| ----- | --------- | --------- | --------- | --------- | --------- | --------- | --------- | --------- |
| Light | `#257DE0` | `#F47230` | `#00B894` | `#F2A600` | `#EE7FAC` | `#008A17` | `#6A4CE2` | `#EC4647` |
| Dark  | `#338CED` | `#E76624` | `#00A888` | `#D28E05` | `#E24D8B` | `#0AAC23` | `#9887EF` | `#EB6263` |

Both sets pass the palette validator on our surfaces (`#FFFFFF` and `#141415`) for colour-blind and normal-vision separation of neighbours. Four light colours are under 3 to 1 against white, so every chart with two or more series has a legend, labels its line ends or bar tips, and offers "Show as a table". A ninth series folds into "Other". Text in charts uses text tokens, never a series colour. One y-axis per chart.

### 2.5 Type

| Style (propel name)       | Use                                          | Latin: size / line height    | Arabic: size / line height |
| ------------------------- | -------------------------------------------- | ---------------------------- | -------------------------- |
| `text-h2-semibold`        | Home request question, sign-in title         | 28 / 1.2                     | 28 / 1.45                  |
| `text-h4-semibold`        | Page title                                   | 20 / 1.2                     | 21 / 1.45                  |
| `text-h6-semibold`        | Dialog title, card value label               | 16 / 1.3                     | 17 / 1.45                  |
| `text-body-sm-semibold`   | Section heading                              | 14 / 1.54                    | 15 / 1.7                   |
| `text-body-sm-regular`    | Request forms, all phone layouts             | 14 / 1.54                    | 15 / 1.7                   |
| `text-body-xs-regular`    | Dense work screens: tables, queues, settings | 13 / 1.54                    | 14 / 1.7                   |
| `text-caption-md-regular` | Metadata, help text                          | 12 / 1.2 (1.5 when it wraps) | 13 / 1.5                   |
| `text-caption-sm-medium`  | Counts and key hints                         | 11 / 1.2                     | 12 / 1.5                   |

- **Latin** stays Inter Variable, self-hosted through Fontsource as today (`apps/web/app/root.tsx:30-33`). The Arabic typeface is bundled the same way, so no page asks another server for a font, image or script (NFR-06). Weights are propel's: 450 regular, 500 medium, 600 semibold.
- **Arabic** is IBM Plex Sans Arabic, weights 400, 500 and 600. Its licence is the SIL Open Font License 1.1, which allows self-hosting and embedding in PDFs. It was chosen over Noto Sans Arabic for three reasons: its vertical proportions were drawn to sit beside a Latin sans, which suits Plane's 28 px controls; it ships as static files, which the PDF renderer chosen in `design.md` (ADR-011) can register; and IBM Plex Mono from the same family is already bundled. Noto Sans Arabic is the fallback if the M1 rendering test fails (section 16).
- The font stack in Arabic is `"Inter Variable", "IBM Plex Sans Arabic", system-ui, sans-serif`. Latin letters and digits inside Arabic text come from Inter, Arabic letters from Plex.
- Arabic rules: one step larger than Latin up to 20 px; never below 12 px; letter spacing always 0; no italics and no uppercase, so emphasis is weight or colour; headings are at most 600.
- Numbers use `tabular-nums` in table columns and time targets only.
- Inputs on phones are 16 px, so iOS does not zoom the page on focus.

### 2.6 Spacing, radius, elevation, motion

|                | Values                                                                                                                                                                                                                                                                          | Source                                                                          |
| -------------- | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- | ------------------------------------------------------------------------------- |
| Spacing        | 4 px base: 4, 8, 12, 16, 24, 32, 48. Page padding 21.6 px desktop, 16 px phone. Header 52 px.                                                                                                                                                                                   | Tailwind scale; `--padding-page`, `--height-header` in `variables.css`          |
| Control height | 24, 28 (default), 32, 36, 40 px. Phone: 44 px for every tappable control in request forms, the request page and the decision bar.                                                                                                                                               | `--control-height-*`; 44 px is new, applied by a `touch` size on our components |
| Radius         | 4 px small controls, 6 px controls, 8 px cards and panels, 12 px dialogs, 16 px top corners of a phone bottom sheet, full for avatars.                                                                                                                                          | `--control-radius-*`, `rounded-lg`, `rounded-xl`                                |
| Elevation      | Borders separate; shadows only lift. `shadow-raised-200` for a selected segment or dragged card, `shadow-overlay-100` for popovers, `shadow-overlay-200` for dialogs.                                                                                                           | `--shadow-*`                                                                    |
| Motion         | 150 ms colour change on hover and press. 200 to 250 ms ease-out for popovers, drawers, toasts. One orchestrated motion: on opening a request, the completed part of the route draws once in 450 ms. Nothing else moves by itself. With `prefers-reduced-motion`, nothing moves. | propel `--animate-*`; the route animation is new                                |

### 2.7 Right-to-left rules

Arabic and right-to-left are new to this codebase: there is no `ar` locale in `packages/i18n/src/locales`, `<html>` is fixed to `lang="en"` (`apps/web/app/root.tsx:58`), and 263 component files use physical classes such as `ml-2` or `border-l`. propel is partly ready: it ships a `DirectionProvider` and uses `rtl:` variants in places (for example `packages/blocks/src/breadcrumb/breadcrumb-navigation-select.tsx:269`).

1. **Direction is set once.** `<html lang dir>` follows the person's language. propel's `DirectionProvider` receives the same value, so menus, tabs and sliders reverse their arrow keys.
2. **New code uses logical utilities only:** `ms-`, `me-`, `ps-`, `pe-`, `start-`, `end-`, `border-s`, `border-e`, `rounded-s-`, `rounded-e-`, `text-start`, `text-end`. A lint rule refuses physical ones in `apps/web/orgdesk/`.
3. **Plane's files are not edited for direction.** `design.md` (ADR-009) converts the compiled CSS instead. The conversion must leave `dir="ltr"` islands alone (rule 7).
4. **Icons that mirror:** chevrons and arrows that mean back, forward, next or open; reply, undo and send-back; send; sidebar toggle; indent and list icons; the help question mark, which becomes `؟`. Progress bars, rating stars and the approval route fill from the start side. A `DirIcon` wrapper holds the list.
5. **Icons that do not mirror:** check marks, close, plus, search, clock, calendar, lock, paperclip, refresh, play, logos, and anything showing a physical object.
6. **Numbers and codes.** Digits are Western (0 to 9) in both languages, with `ar-u-nu-latn-ca-gregory` passed to `Intl`, so amounts, dates and codes look the same in both. Item codes such as IT-142 are always wrapped in `<bdi dir="ltr">` by the `ItemCode` atom; without it the code would display as 142-IT inside Arabic text. File names, email addresses, web addresses, server names and formulas are isolated the same way.
7. **Left-to-right islands.** Inputs for email, web address, server, port and formulas keep `dir="ltr"` and left alignment in Arabic. The formula editor is always left to right.
8. **Mixed text.** Anything a person typed (titles, comments, answers, names) is rendered with `dir="auto"` by the `UserText` atom, and inline values inside a sentence are wrapped in `<bdi>`. Sentences are never built by joining fragments; each string is a whole sentence with named placeholders.
9. **Tables, boards, forms and navigation mirror.** The first column and the sidebar are on the right. Board columns run right to left.
10. **Time axes do not mirror.** FR-07 keeps Gantt time running left to right. The same rule applies to every plotted time axis (line charts, workload, Gantt), so the product never has two time directions. In the Gantt, the task list moves to the right and the timeline scrolls as before. Chart titles, legends and labels are in Arabic and aligned to the start. Bar lists made of rows mirror, because they are tables. This is to be confirmed with Arabic readers (section 14).
11. **PDFs and emails** use the report's or recipient's language, the same two typefaces embedded, and the same rules 6 to 8.

## 3. Navigation

Rewritten on 2026-12-17 for SRS 2.0. There is one navigation: Plane's. Nothing permanent is added to the top bar. A running timer shows there while it runs (FR-25). **The picture is screen 1 of [mockups/structure.html](mockups/structure.html)**, in English and Arabic, light and dark, wide and phone; this section says only what the picture cannot.

### 3.1 The sidebar

Three parts, and nothing else.

| Part                                  | Entries                                                                                                                                                                                                                                                                                                                | Who sees it                                                   |
| ------------------------------------- | ---------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- | ------------------------------------------------------------- |
| The person's pages                    | **New work item** (button; "New request" for a person who can only send requests) · **Your work** with the count of what waits · **Inbox** with the unread count · **Stickies** · **Dashboards**                                                                                                                       | Everyone                                                      |
| The organization's name (one section) | The **departments** the person is in or holds a role in. Each opens to **Requests** with the number of open ones, then its folders, projects, lists, request types and issue types, in the department's order. After the departments: the shared **projects** the person can open. Favourites stay above, as in Plane. | A place shows only to somebody with a role on it or inside it |
| More                                  | Projects (all one may open), Views, Templates, Archives, Clients (M5)                                                                                                                                                                                                                                                  | Each entry as before                                          |

- **Gone:** the section "Workspace", "Home", "Drafts" (now a tab of Your work), "Analytics" (now in Dashboards), "Active cycles", the edition badge, the separate headings "Departments" and "Projects".
- **An org admin** sees the departments they are in, like everybody. All departments are in Settings, "Departments and teams". This keeps the sidebar a list of one's own places and keeps an org admin from reading names of projects they have no role in.
- **A project** opens to Work items, Cycles, Modules, Views, Docs. **A list** opens to Work items, Views, Docs. **A request or issue type** opens the New request window on that type for those who may send it, and has "Open the builder" in its menu for those who may build it.
- **"+"** at the organization, a department and a folder offers only what the person may add there; **three dots** hold Rename, Settings, People and roles, Move to, Delete. The picture shows both menus.
- **Empty.** A person with no department and no project sees their pages and "More" only, without an empty section.
- **Phone.** The sidebar is Plane's drawer. The tree keeps its indentation; a row is 44 px high.
- **Why no entry "Requests" for everyone:** a person's requests are the tab "My requests" of Your work, and a list of request types is the picker of the New work item window and the tree itself.

### 3.2 What each person sees

| Person                           | In the organization's section                                                   | Your work tabs                                                |
| -------------------------------- | ------------------------------------------------------------------------------- | ------------------------------------------------------------- |
| Employee who only sends requests | Their department with the request and issue types they may send                 | Overview, Personal tasks, My requests, Drafts                 |
| Approver                         | The same                                                                        | Adds Approvals with a count                                   |
| Resolver                         | The department with Requests and its number                                     | Adds To resolve with a count, and My teams when in a team     |
| Editor of a project              | The project under its department, or among the shared projects                  | Adds Assigned to me, and More (Created, Subscribed, Activity) |
| Manager of a department          | Everything in the department, with "+" and the three-dots menus                 | As resolver                                                   |
| Org admin                        | Only the departments they are in. Settings gains the organization's pages (5.4) | As their other roles                                          |

Tabs that would be empty for good are not shown. A person who has never had an approval step has no Approvals tab; once they have had one, the tab stays and can be empty.

### 3.3 Top bar

| Part                                          | State     | Notes                                                                                                                                                                                                  |
| --------------------------------------------- | --------- | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------ |
| The organization's name on top of the sidebar | Changed   | Shows the organization's logo and name (FR-01). "Create workspace" and the invitations list are removed: there is one organization (`design.md`). The word "workspace" is not shown anywhere (TK-403). |
| Search commands                               | Extended  | Command menu, 8.8                                                                                                                                                                                      |
| Inbox icon                                    | Extended  | Plane's notifications page also lists request and approval notices (8.7)                                                                                                                               |
| Help menu                                     | Changed   | Links set by org admins (FR-01.7), keyboard shortcuts, About. Plane's documentation, forum, "What's new" and version link are removed.                                                                 |
| "Star us on GitHub"                           | Removed   | FR-01.6                                                                                                                                                                                                |
| User menu                                     | Unchanged | Settings, sign out                                                                                                                                                                                     |

## 4. Status language

One rule covers every screen, email and PDF: **the text says the status, the icon shape repeats it, and the colour says whose move it is.** A status is never shown by colour alone, and never by icon alone outside the route.

| Status (FR-13.1)      | Icon (propel name; shape)                       | Family: whose move                   | Notes                                                                 |
| --------------------- | ----------------------------------------------- | ------------------------------------ | --------------------------------------------------------------------- |
| Draft                 | `CircleDashedOutline`; dashed ring              | Grey: nobody yet                     | Only its requester sees a draft                                       |
| Waiting for approval  | `HourglassOutline`; hourglass                   | Yellow: approvers                    | Always followed by the step, see below                                |
| Changes requested     | `UndoOutline`; return arrow, mirrored in Arabic | Orange: the requester                | Shown with the approver's comment and an "Edit and send again" button |
| Open                  | `CircleOutline`; empty ring                     | Indigo: the department               |                                                                       |
| In progress           | `StartedGroupIcon`; half-filled ring            | Indigo: the department               |                                                                       |
| Waiting for requester | `PauseOutline`; pause                           | Orange: the requester                | The resolution target shows "Paused"                                  |
| Resolved              | `TickCircleOutline`; ring with a check          | Emerald: done, requester may confirm |                                                                       |
| Closed                | `CheckDoneOutline`; double check                | Grey: nobody                         |                                                                       |
| Rejected              | `CloseCircleOutline`; ring with a cross         | Crimson: stopped by a decision       | Shown with the reason                                                 |
| Cancelled             | `BlockingOutline`; ring with a slash            | Grey: nobody                         |                                                                       |

**Approval steps.** While a request waits for approval, the status is followed by the step. In a list chip it is one phrase, "Waiting for approval (step 2 of 3: IT budget)". On the item page it is a sentence in the same line: "Waiting for approval", then "Step 2 of 3: IT budget. Waiting for Huda Al-Sayed since Tuesday." In a table cell or email subject, where there is one line, it is written as FR-13.2 has it: "Waiting for approval (step 2 of 3: IT budget)". Lists add the `MiniRoute`, a row of short marks: filled for a finished step, an outlined taller mark for the current one, a thin outline for the rest.

**The approval route.** The full `ApprovalRoute` is an ordered list of stops: Submitted, each approval step, the department's work, Done. It runs along the top of request detail on wide screens and down the page on narrow ones.

| Stop state        | Marker                                           | Line to the next stop | Text                                                           |
| ----------------- | ------------------------------------------------ | --------------------- | -------------------------------------------------------------- |
| Finished          | Filled accent circle with a check                | Solid                 | Who decided and when: "Approved Tue 15 Dec"                    |
| Current           | Accent ring with a centre dot, label in semibold | Dashed                | "Waiting for 2 days" in the yellow family's text colour        |
| Not started       | Thin neutral ring                                | Dashed                | Who will be asked: a person, or "Any one of Finance approvers" |
| Skipped (FR-12.9) | Dashed neutral ring with a skip arrow            | Dashed                | "Skipped: the price is under 1,500 USD"                        |
| Sent back         | Orange circle with the return arrow              | Stops here            | The comment                                                    |
| Rejected          | Crimson circle with a cross                      | Stops here            | The reason                                                     |

Further marks on a stop: "Sara for Omar" when a stand-in decided (FR-16.4); a warning triangle and "Asked the department managers because no approver was active" for a fallback (FR-12.11); "Everyone must approve: 2 of 3 so far" for an all-must-approve step. Screen readers get the state as words before each stop ("Done:", "Current step:"), and the current stop has `aria-current="step"`.

**Working statuses (FR-13.5).** A department's own status, such as "Waiting for supplier", shows its own name with the icon and family of the standard status it is linked to.

**Work item statuses (FR-37).** The six groups in order, with Plane's group icons and one new one: Backlog (dashed ring), Todo (empty ring), In progress (half-filled ring), **Blocked** (ring with a horizontal bar, the orange family: somebody outside the assignee must act), Done (filled ring with a check), Cancelled (ring with a cross). Blocked never relies on colour: the icon and the group's name are always there. Further marks on an approval stop: a late step shows "Late by 1 day" in danger text, and a handed-over step "Handed over to {alternative} on {date}" (8.27).

**Time targets.** `TimeTargetMeter` is an icon and a short text: clock and "1d 3h left"; warning triangle and "35m left" in warning text from 80% (FR-15.5); alert circle and "Late by 1h 20m" in danger text, semibold; pause and "Paused"; check and "Target met". **Project health** (FR-27.3) uses the same pattern: check and "On track" (emerald), warning triangle and "At risk" (yellow), alert circle and "Late" (crimson).

## 5. Integration map: every Plane page

All 64 pictures of Plane v1.5.2 in `tmp/plane-screens/` were looked at, and the pages were opened in the running app. Each row says what the page does today, what this design adds, changes or removes, the file to extend, and who sees the result. "Unchanged" means the page stays exactly as Plane ships it, apart from the removals in section 7.

**Version 2.0 (the structure).** The rows about the sidebar, Home, Drafts, Your work, Analytics, the Members pages and States were rewritten on 2026-12-17; section 3 and the pictures of [mockups/structure.html](mockups/structure.html) are the reference for them.

State words: **Extended** gains something. **Changed** loses or swaps something. **Unchanged**. **Removed**.

### 5.1 The shell

| Plane part                 | Today                                                                                                  | Add, change or remove                                                                                                                                                                                                                                | File to extend                                                                                                       | Who sees it                              |
| -------------------------- | ------------------------------------------------------------------------------------------------------ | ---------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- | -------------------------------------------------------------------------------------------------------------------- | ---------------------------------------- |
| Top bar                    | Workspace switcher, command search, inbox, help, "Star us on GitHub", user menu                        | **Changed.** Remove the GitHub link. Logo and name from branding.                                                                                                                                                                                    | `C/navigation/top-navigation-root.tsx:94-95`                                                                         | Everyone                                 |
| Sidebar, top list          | New work item, Home, Drafts, Your work, Stickies                                                       | **Changed.** Your work with its count, Inbox with the unread count, Stickies, Dashboards. Home and Drafts leave the sidebar: the start page is the overview of Your work, and Drafts is one of its tabs. Button label by what the person can create. | `C/workspace/sidebar/sidebar-menu-items.tsx:31`, `packages/constants/src/workspace.ts:201-281`                       | Everyone                                 |
| Sidebar, Workspace section | Projects, More: Views, Analytics, Active cycles, Archives                                              | **Changed.** The section is gone. Its pages are in "More" at the end: Projects, Views, Templates, Archives, and Clients from M5. Analytics is reached from Dashboards. Active cycles and the upgrade badges are removed.                             | Same constants file; `C/workspace/sidebar/extended-sidebar-item.tsx:27`, `workspace-menu-item.tsx:21`                | As section 3                             |
| Sidebar, Projects section  | Collapsible tree of joined projects                                                                    | **Changed.** One section headed by the organization's name: the tree of departments, folders, projects, lists and types that the person has a role in, then the shared projects (3.1).                                                               | `C/workspace/sidebar/projects-list.tsx:38`, `projects-list-item.tsx`, `project-navigation.tsx`                       | Everyone, each their own places          |
| Sidebar, bottom            | "Community" badge that opens paid plans                                                                | **Removed.**                                                                                                                                                                                                                                         | `C/sidebar/sidebar-wrapper.tsx:87`, `C/workspace/edition-badge.tsx:19`                                               | Nobody                                   |
| Workspace menu             | Switch workspace, create workspace, invitations, settings, sign out                                    | **Changed.** One workspace: remove create and invitations.                                                                                                                                                                                           | `C/workspace/sidebar/workspace-menu-root.tsx`                                                                        | Everyone                                 |
| Help menu                  | Documentation, forum, "What's new", shortcuts, version                                                 | **Changed.** Org admin links (FR-01.7), shortcuts, About (FR-01.5).                                                                                                                                                                                  | `C/workspace/sidebar/help-section/root.tsx:61-73`                                                                    | Everyone                                 |
| Command menu               | Create, navigate, help and account commands                                                            | **Extended.** New request, New personal task, Go to approvals, Ask AI. Remove New workspace, Open a workspace and the help commands that open Plane's sites.                                                                                         | `C/power-k/config/commands.ts`, `creation/`, `navigation/`, `help-commands.ts:40-63`                                 | Everyone; AI commands only when AI is on |
| New work item window       | Project picker, title, description with Plane's AI buttons, property chips, Create more, Discard, Save | **Extended.** Picker lists request types and Personal task. A request type swaps the body for its form. AI help and the proposal list (section 9).                                                                                                   | `C/issues/issue-modal/form.tsx:371`, `components/project-select.tsx:22`, `components/description-editor.tsx:246-290` | Everyone                                 |
| Peek view                  | A work item beside the list it came from                                                               | **Extended.** Shows a request with route and decision bar. Opens from Your work and from a queue. Needs direction-neutral edges for Arabic.                                                                                                          | `C/issues/peek-overview/view.tsx:48,133,289`                                                                         | Everyone who can open the item           |

### 5.2 Workspace pages

| Plane page                     | Today                                                                                        | Add, change or remove                                                                                                                                                                                                                             | File to extend                                                                                                              | Who sees it                                       |
| ------------------------------ | -------------------------------------------------------------------------------------------- | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- | --------------------------------------------------------------------------------------------------------------------------- | ------------------------------------------------- |
| Home                           | Greeting, "Your quickstart guide" about Plane, Quicklinks, Recents, Stickies, Manage widgets | **Removed** as a page. Its widgets Quick links and Recent, and our Shortcuts, are blocks of the overview of Your work (8.1). The quickstart guide is removed.                                                                                     | `C/home/home-dashboard-widgets.tsx:22` (the widget list), `C/home/root.tsx`, `C/home/widgets/`                              | Nobody                                            |
| Drafts                         | Half-written work items                                                                      | **Changed.** A tab of Your work, with request drafts in it. The old address leads there.                                                                                                                                                          | `W/(projects)/drafts/`, `C/issues/workspace-draft/`                                                                         | Everyone                                          |
| Your work, own page            | Tabs Summary, Assigned, Created, Subscribed, Activity; person panel                          | **Extended.** The start page. Tabs Overview, Assigned to me, My teams, Personal tasks, My requests, To resolve, Approvals, Drafts, More, and Time in M6 (8.3).                                                                                    | `W/(projects)/profile/[userId]/navbar.tsx:25`, `mobile-header.tsx`, `packages/constants/src/profile.ts:10,19`, `C/profile/` | The person only                                   |
| Your work, someone else's page | The same tabs for another person                                                             | **Extended.** No private tabs. An Access tab says why this person can read what they can (FR-04.5).                                                                                                                                               | Same files; `C/profile/sidebar.tsx`                                                                                         | Access tab: org admins and that person's managers |
| Stickies                       | Personal notes                                                                               | **Unchanged.**                                                                                                                                                                                                                                    |                                                                                                                             | Everyone                                          |
| Inbox (notifications)          | Notices about work items; All and Mentions                                                   | **Extended.** Request and approval notices in the same list, opening the peek view. A filter "Requests and approvals".                                                                                                                            | `W/(projects)/notifications/`, `C/workspace-notifications/root.tsx`, `notification-card/`                                   | Everyone                                          |
| Projects                       | Cards of projects, create project                                                            | **Extended.** Table layout with health, budget, manager, client (FR-27.2). Create project asks for manager and client.                                                                                                                            | `W/(projects)/projects/`, `C/project/`                                                                                      | Project members, project managers                 |
| Views (workspace)              | Saved filters over all work items, in a table                                                | **Extended.** Nested filter groups, share with an audience (FR-10).                                                                                                                                                                               | `W/(projects)/workspace-views/`, `C/rich-filters/filters-row.tsx:34`                                                        | As Plane, plus audiences                          |
| Analytics                      | Tabs Overview and Work items; project picker                                                 | **Changed.** No sidebar entry. The page "Dashboards" (8.29) opens Plane's Overview and Work items tabs from its Ready-made tab. Overview shows counts only to org admins who cannot open the items (FR-04.8). Workload is a ready-made dashboard. | `C/analytics/tabs.tsx:11`, `use-analytics-tabs.tsx`, `C/analytics/overview/`                                                | Dashboards by audience. Workload: managers.       |
| Active cycles                  | An offer for Plane's paid plan                                                               | **Removed** with its sidebar entry.                                                                                                                                                                                                               | `W/(projects)/active-cycles/page.tsx:23`, `C/active-cycles/workspace-active-cycles-upgrade.tsx:77`                          | Nobody                                            |
| Archives                       | Archived projects' items                                                                     | **Unchanged.**                                                                                                                                                                                                                                    |                                                                                                                             | As Plane                                          |

### 5.3 Project and list pages

| Plane page                                         | Today                                                                              | Add, change or remove                                                                                                                         | File to extend                                                                                     | Who sees it                                         |
| -------------------------------------------------- | ---------------------------------------------------------------------------------- | --------------------------------------------------------------------------------------------------------------------------------------------- | -------------------------------------------------------------------------------------------------- | --------------------------------------------------- |
| Work items: list, board, calendar, table, timeline | Plane's layouts with filters and Display                                           | **Extended.** Custom field columns and filters, work item type as a property, nested filters. The same layouts show a department's requests.  | `C/issues/issue-layouts/list/base-list-root.tsx:50`, `roots/`, `filters/`, `properties/`           | Project members; resolvers and managers for a queue |
| Timeline layout                                    | Bars by start and due date                                                         | **Extended.** Dependency lines, baseline, milestones, day view (FR-22).                                                                       | `C/gantt-chart/root.tsx:40`, `chart/main-content.tsx:48`                                           | Project members                                     |
| Work item page                                     | Title, property row, description, toolbar, activity and comments, Properties panel | **Extended.** Custom fields in the Properties panel, time logged, linked request. For a request: route, answers, readers, decision bar (8.4). | `C/issues/issue-detail/main-content.tsx`, `sidebar.tsx`, `sidebar-sections.tsx`, `issue-activity/` | Whoever can open the item                           |
| Cycles, Modules                                    | Plane's cycles and modules                                                         | **Unchanged.** Absent in a list.                                                                                                              |                                                                                                    | Project members                                     |
| Views (project)                                    | Saved filters of one project                                                       | **Extended.** Nested filters, audiences. A list has them too.                                                                                 | `C/views/`, `C/rich-filters/`                                                                      | Project members; resolvers                          |
| Pages and the page editor                          | Documents with Plane's AI menu                                                     | **Extended.** AI menu uses our server (section 9). Called Docs on screen (TK-403).                                                            | `C/pages/editor/ai/menu.tsx`, `ask-pi-menu.tsx`                                                    | Project members                                     |
| Intake                                             | A suggestion box with accept and decline, off by default                           | **Unchanged**, off by default. Its settings text says to use a request type for requests to a department (section 10).                        | `C/project/settings/features-list.tsx:20`                                                          | Project members, when a project turns it on         |
| Project archives                                   | Archived items                                                                     | **Unchanged.**                                                                                                                                |                                                                                                    | Project members                                     |

### 5.4 Settings

| Plane page                           | Today                                                                   | Add, change or remove                                                                                                                                                                                                                                                                                                    | File to extend                                                                                     | Who sees it                                |
| ------------------------------------ | ----------------------------------------------------------------------- | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------ | -------------------------------------------------------------------------------------------------- | ------------------------------------------ |
| Workspace: General                   | Logo, name, size, address, timezone, delete workspace                   | **Changed.** Becomes the branding page: name, logos, favicon, main colour with preview, support contact, default language. Remove company size and delete.                                                                                                                                                               | `W/(settings)/settings/(workspace)/page.tsx`, `C/workspace/settings/workspace-details.tsx`         | Org admins with the branding permission    |
| Workspace: Members                   | Members and three fixed roles, invite                                   | **Changed.** People: manager, departments, teams, roles, invitations, deactivate (FR-02). Plane's role column is replaced by ours.                                                                                                                                                                                       | `W/(settings)/settings/(workspace)/members/`                                                       | Org admins with the people permission      |
| Workspace: Billing and plans         | Offers for paid plans                                                   | **Removed.**                                                                                                                                                                                                                                                                                                             | `W/(settings)/settings/(workspace)/billing/`, `packages/constants/src/settings/workspace.ts:44-47` | Nobody                                     |
| Workspace: Exports                   | Export work items                                                       | **Extended.** Imports and exports: CSV import as a wizard (FR-28).                                                                                                                                                                                                                                                       | `W/(settings)/settings/(workspace)/exports/`                                                       | Holders of the import or export permission |
| Workspace: Webhooks, Integrations    | Outgoing calls to other systems                                         | **Removed** from the menu while their endpoints are off (`design.md`).                                                                                                                                                                                                                                                   | `packages/constants/src/settings/workspace.ts`                                                     | Nobody                                     |
| Workspace: new entries               |                                                                         | **New pages:** Departments and teams (8.31), Roles, Statuses (8.30), Labels, Audit log (section 6).                                                                                                                                                                                                                      | `packages/constants/src/settings/workspace.ts`                                                     | Org admins by permission                   |
| Project: General                     | Name, description, cover, identifier, network                           | **Extended.** Client, manager, budget, health (FR-21, FR-27).                                                                                                                                                                                                                                                            | `W/(settings)/settings/projects/[projectId]/page.tsx`                                              | Project managers                           |
| Project: Members                     | Members, project lead, default assignee                                 | **Changed.** The page gives way to the window "People and roles" (8.26), the same for every place.                                                                                                                                                                                                                       | `.../members/`                                                                                     | Managers of the place                      |
| Project: Features                    | Switches for Cycles, Modules, Views, Pages, Intake, with upgrade badges | **Changed.** Remove the upgrade badges and paid rows.                                                                                                                                                                                                                                                                    | `C/project/settings/features-list.tsx:20`                                                          | Project managers                           |
| Project: States                      | States in five groups                                                   | **Changed.** Shows the status set the project uses, in six groups with Blocked; read-only where the set is shared (8.30). A department's request statuses stay fixed (FR-13.5).                                                                                                                                          | `.../states/`                                                                                      | Maintainers and managers                   |
| Project: Labels, Estimates           | Plane's labels and estimates                                            | **Unchanged.** Estimates loses its documentation link and upgrade badge.                                                                                                                                                                                                                                                 | `C/estimates/root.tsx`, `create/stage-one.tsx:55`                                                  | Project managers                           |
| Project: Automations                 | Auto-archive and auto-close                                             | **Extended.** Rules with conditions and actions, and the section "Repeating work" with the project's schedules (FR-17, FR-24, 8.25).                                                                                                                                                                                     | `.../automations/`                                                                                 | Project and department managers            |
| Project: new entries                 |                                                                         | **New pages:** Work item types, Custom fields (section 6). A department's settings are one page with the tabs General, Folders, Statuses, Labels, Work item types, Custom fields, Automations; its request types are places in the sidebar. Templates are not a settings page: they have one page in the sidebar (8.25). | `packages/constants/src/settings/project.ts`                                                       | Project and department managers            |
| Profile: Profile, Security, Activity | Name, picture, password, own activity                                   | **Unchanged.** Password hidden when single sign-on is the only method.                                                                                                                                                                                                                                                   |                                                                                                    | Everyone                                   |
| Profile: Preferences                 | Theme, timezone, language, first day of week                            | **Extended.** Arabic in the language list. Leave and stand-in (FR-16).                                                                                                                                                                                                                                                   | `(all)/settings/profile/[profileTabId]/page.tsx`, `C/profile/`                                     | Everyone                                   |
| Profile: Notifications               | Email switches for work items                                           | **Extended.** Switches for requests, approvals and time targets (FR-14).                                                                                                                                                                                                                                                 | Same                                                                                               | Everyone                                   |
| Profile: Personal access tokens      | API tokens                                                              | **Removed** from the menu while the endpoint is off.                                                                                                                                                                                                                                                                     | `packages/constants/src/settings/profile.ts`                                                       | Nobody                                     |

### 5.5 Sign-in, errors and the admin console

| Plane page                                          | Today                                                                                | Add, change or remove                                                                                                                                  | File to extend                                                                                   | Who sees it             |
| --------------------------------------------------- | ------------------------------------------------------------------------------------ | ------------------------------------------------------------------------------------------------------------------------------------------------------ | ------------------------------------------------------------------------------------------------ | ----------------------- |
| Sign-in                                             | Email, password or code, other providers, links to Plane's terms                     | **Changed.** Brand band with logo and name, the organization's sign-in methods, no links to Plane. No sign-up.                                         | `C/auth-screens/auth-base.tsx:17`, `C/account/terms-and-conditions.tsx:17-18`                    | Everyone                |
| Onboarding, create workspace, workspace invitations | Plane's first-run pages                                                              | **Removed.** Invitations land on sign-in and then on Your work. The page behind a team's invite link is new (8.31).                                    | `(all)/workspace-invitations/page.tsx`, `(all)/create-workspace/`, `(all)/onboarding/`           | Nobody                  |
| Error and not-found pages                           | "Something went wrong" with links to Plane's support, status page and social account | **Changed.** Plain text, Reload, Go to home, the organization's support contact. Not-found says the same for "does not exist" and "not yours" (FR-04). | `apps/web/app/error/prod.tsx:18-28`                                                              | Everyone                |
| Admin console: General                              | Instance name, telemetry switch                                                      | **Changed.** Remove the telemetry text and link.                                                                                                       | `apps/admin/app/(all)/(dashboard)/general/form.tsx`                                              | Console account         |
| Admin console: Email                                | Mail server form, send test                                                          | **Extended.** Password never shown, deleted when the server changes, delivery failures list (FR-30).                                                   | `apps/admin/app/(all)/(dashboard)/email/email-config-form.tsx:64-108`, `test-email-modal.tsx:36` | See section 10, point 3 |
| Admin console: Authentication                       | Codes, passwords, Google, GitHub, GitLab, Gitea                                      | **Extended.** The organization's single sign-on, allowed domain, test (FR-05).                                                                         | `apps/admin/app/(all)/(dashboard)/authentication/`                                               | See section 10, point 3 |
| Admin console: Artificial intelligence              | OpenAI model name and key, links to OpenAI and to Plane's sales                      | **Changed.** Our AI server form (9.1).                                                                                                                 | `apps/admin/app/(all)/(dashboard)/ai/form.tsx`                                                   | See section 10, point 3 |
| Admin console: Workspaces, Images in Plane          | Workspace list; Unsplash key                                                         | **Removed** from the menu. One workspace; no outside image service (NFR-06).                                                                           | `apps/admin/app/(all)/(dashboard)/sidebar-menu.tsx`                                              | Nobody                  |
| Public pages (`apps/space`)                         | Published views and public intake forms                                              | **Removed.** `design.md` turns the public address off.                                                                                                 | Proxy and gate, not the interface                                                                | Nobody                  |

**Count.** 53 Plane pages and shell parts are listed. 38 are extended or changed in place, 7 are unchanged, and 8 are removed or hidden. 7 new pages remain (section 6).

## 6. What is truly new

### 6.1 New pages

Each of these was first tried against a Plane page. The reason says why none fits. All seven use Plane's settings layout or list page layout, so none brings a new frame.

| #   | Page                                                                       | Where it lives                               | Why nothing in Plane fits                                                                                                                                                                                      | FR             |
| --- | -------------------------------------------------------------------------- | -------------------------------------------- | -------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- | -------------- |
| 1   | Work item types and forms (for a department: Request types)                | Project settings, under Work structure       | Plane CE has one fixed form for every work item. There is no form builder and no ordered approval steps. One builder serves both projects and departments, with tabs Form, Approval, Time targets, Help links. | 09, 12, 15, 18 |
| 2   | Custom fields                                                              | Project settings, under Work structure       | Plane CE has no fields beyond its fixed properties. Labels cannot hold a number, a date or a formula.                                                                                                          | 08, 19         |
| 3   | Templates, with the editor of one template and the table for creating many | The sidebar's section "More" (8.25)          | Plane CE has no templates, and no page that lists things of three kinds across projects. A template is used in several projects, so project settings would hide it from the people who use it.                 | 24             |
| 4   | Departments and teams, with a team's page (8.31)                           | Settings                                     | Plane knows members and projects only. It has no organization structure to attach managers, queues and audiences to.                                                                                           | 03             |
| 5   | Roles, and the window People and roles of a place (8.26)                   | Settings; the three-dots menu of every place | Plane has three fixed roles and one Members page per project. Editable roles and one window for every kind of place need their own.                                                                            | 04             |
| 8   | Dashboards (8.29)                                                          | The sidebar, among the person's pages        | Plane's Analytics has fixed charts. A grid of widgets that a person arranges does not exist.                                                                                                                   | 20             |
| 9   | Statuses and Labels of the organization and of a department (8.30)         | Settings; a department's settings            | Plane keeps states and labels per project only.                                                                                                                                                                | 37             |
| 6   | Audit log                                                                  | Workspace settings                           | Plane records activity per work item only. There is no organization-wide record, and none of sign-ins or settings.                                                                                             | 06             |
| 7   | Clients: list and client page                                              | Sidebar, Workspace, More                     | Plane has no client. A module or a label cannot carry contacts, logos for reports, or a list of that client's projects.                                                                                        | 21             |

Things that were pages in version 1.0 and are now part of a Plane page: the portal (Home widget and the New work item window), My approvals and My work (tabs of Your work), dashboards and workload (tabs of Analytics), the queue (Plane's work item layouts), branding, people, email, sign-in methods and AI settings (Plane's settings pages), time targets (a tab of the builder), leave and stand-in (profile preferences), timesheet (a tab of Your work), reports and CSV import (windows opened from a project and from Exports).

### 6.2 New components

"New" lives in `apps/web/orgdesk/components/`. Everything else on a screen is Plane's or propel's component, used as it is or wrapped.

| Component                                                                             | Why Plane has nothing for it                                                                                     | Used in                                                | FR             |
| ------------------------------------------------------------------------------------- | ---------------------------------------------------------------------------------------------------------------- | ------------------------------------------------------ | -------------- |
| **ApprovalRoute**, with a small form MiniRoute                                        | Plane has no ordered multi-step progress. Its state groups are unordered categories.                             | Item page, peek view, New work item window, list chips | 11, 12, 13, 16 |
| **DecisionBar**                                                                       | Plane has no action that needs a reason and is final.                                                            | Item page and peek view                                | 12.7 to 12.10  |
| **FormBuilder** and **FormRenderer**                                                  | No form builder in CE.                                                                                           | Types and forms page; New work item window             | 09, 11         |
| **ApprovalChainEditor**                                                               | No approval steps in Plane.                                                                                      | Types and forms page                                   | 12             |
| **AudiencePicker**                                                                    | Plane's member picker chooses people only, not departments, groups, roles or "manager of".                       | Every share and step setting                           | 03.5           |
| **AccessExplainer**                                                                   | Plane never explains why someone can see something.                                                              | Access tab on a person; "Who can read this"            | 04.5, 11.7     |
| **FormulaEditor**                                                                     | No formulas in Plane.                                                                                            | Custom fields page                                     | 19.6           |
| **DashboardGrid**, **DashboardCard**, **CardEditor**                                  | Plane's analytics are fixed charts. Its chart parts are reused inside the cards (`packages/blocks/src/charts/`). | Analytics, Dashboards tab                              | 20             |
| **WorkloadGrid**                                                                      | No capacity view in CE.                                                                                          | Analytics, Workload tab                                | 26             |
| **Timer** and **TimesheetGrid**                                                       | No time tracking in CE.                                                                                          | Item page; Your work, Time tab                         | 25             |
| **ReportBuilder** with **PaperPreview**                                               | Plane exports data files, not a designed PDF.                                                                    | A window opened from a project                         | 23             |
| **CsvImportWizard**                                                                   | Plane's import is for other tools' exports and is a paid feature in parts.                                       | Workspace settings, Imports and exports                | 28             |
| **BrandPreview** with **ContrastNotice**                                              | Plane's theme editor is per person and does not check contrast.                                                  | Workspace settings, General                            | 01             |
| **AssistantButton**, **AssistantPanel**, **PlanWindow** (replace AiProposalList, 9.4) | Plane has no AI panel and no list of changes to confirm.                                                         | Every page behind sign-in                              | 32, 34         |

Extended, not new: the status chip and property row (Plane's state and property buttons with our status table from section 4), the time target chip (Plane's date chip with an icon and a sentence), the condition builder (Plane's rich filters with OR groups), field inputs (Plane's property selects, plus inputs for money, rating, progress, link and file), the comment box with a private note mode, the timeline with dependency lines, the AI popover and the page editor's AI menu.

Dropped from version 1.0: the app rail, the bottom tab bar, the list-beside-detail template, the portal home, the separate status badge.

## 7. Promotions and outside links to remove (FR-01.6)

Every place found where the product advertises Plane, offers a paid plan, or links to a site outside the organization. The About entry in the help menu keeps the licence and the link to the source code, as FR-01.5 and the licence require. That is the one exception.

| What the person sees                                               | File                                                                                                                                                                                                                                 | What happens to it                                       |
| ------------------------------------------------------------------ | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------ | -------------------------------------------------------- |
| "Star us on GitHub" in the top bar                                 | `C/navigation/top-navigation-root.tsx:95`, `W/(projects)/star-us-link.tsx:16-40`, text in `packages/i18n/src/locales/en/home.json:67`                                                                                                | Removed                                                  |
| "Community" badge and the paid plans window                        | `C/sidebar/sidebar-wrapper.tsx:87`, `C/workspace/edition-badge.tsx:19,29`, `C/license/modal/`                                                                                                                                        | Removed                                                  |
| "Your quickstart guide": "Make Plane yours" and three more cards   | `C/home/home-dashboard-widgets.tsx`, `C/home/widgets/empty-states/`, `packages/i18n/src/locales/en/home.json:4-30`                                                                                                                   | Replaced by Shortcuts that org admins set (FR-01.7)      |
| Help menu: Documentation, Forum, "What's new"                      | `C/workspace/sidebar/help-section/root.tsx:61,70,73`, `C/global/product-updates/`, `C/common/latest-feature-block.tsx:23`                                                                                                            | Replaced by org admin links, shortcuts, About            |
| Command menu: open documentation, join the forum, report a bug     | `C/power-k/config/help-commands.ts:40,53,63`                                                                                                                                                                                         | Removed                                                  |
| Active cycles page that offers the Pro plan                        | `W/(projects)/active-cycles/page.tsx:23`, `C/active-cycles/workspace-active-cycles-upgrade.tsx:77`                                                                                                                                   | Page and sidebar entry removed                           |
| Billing and plans page                                             | `W/(settings)/settings/(workspace)/billing/`, `C/workspace/billing/`, `packages/constants/src/settings/workspace.ts:44-47`, `packages/constants/src/payment.ts`                                                                      | Removed                                                  |
| "Pro" and upgrade badges beside features                           | `C/workspace/upgrade-badge.tsx`, used in `C/project/settings/features-list.tsx:20`, `C/workspace/sidebar/extended-sidebar-item.tsx:27`, `workspace-menu-item.tsx:21`, `C/estimates/create/stage-one.tsx:55`; `C/common/pro-icon.tsx` | Removed. A feature we do not offer is not listed.        |
| Upgrade banner when several work items are selected                | `C/issues/bulk-operations/root.tsx:38`                                                                                                                                                                                               | Replaced by our bulk actions (FR-32.6 uses the same bar) |
| Documentation links on settings pages                              | `packages/constants/src/settings/docs.ts`, `C/estimates/root.tsx`                                                                                                                                                                    | Removed                                                  |
| Project settings empty page linking to plane.so                    | `W/(settings)/settings/projects/page.tsx:38`                                                                                                                                                                                         | Link removed                                             |
| Workspace invitations page with links to Plane                     | `apps/web/app/(all)/workspace-invitations/page.tsx:141,148`                                                                                                                                                                          | Page removed                                             |
| Error page: Contact Support, Status Page, a social account         | `apps/web/app/error/prod.tsx:18,23,28`                                                                                                                                                                                               | Replaced by the organization's support contact           |
| Links to Plane's terms and privacy policy on sign-in               | `C/account/terms-and-conditions.tsx:17-18`                                                                                                                                                                                           | Removed, or the organization's own policy link           |
| Page metadata that names app.plane.so                              | `apps/web/app/root.tsx:93`, `packages/constants/src/metadata.ts`, `packages/constants/src/endpoints.ts`                                                                                                                              | Organization name and its own address                    |
| Admin console: help links to documentation, forum, GitHub          | `apps/admin/app/(all)/(dashboard)/sidebar-help-section.tsx`                                                                                                                                                                          | Removed                                                  |
| Admin console, AI page: links to OpenAI and "get in touch with us" | `apps/admin/app/(all)/(dashboard)/ai/form.tsx`                                                                                                                                                                                       | Removed with the old form                                |
| Admin console, General: telemetry text and link                    | `apps/admin/app/(all)/(dashboard)/general/form.tsx`, `apps/admin/components/instance/setup-form.tsx`                                                                                                                                 | Removed. Telemetry is off (NFR-06).                      |
| Admin console: "Images in Plane", an Unsplash key                  | `apps/admin/app/(all)/(dashboard)/image/form.tsx`                                                                                                                                                                                    | Page hidden                                              |
| Admin console: "Redirect to Plane", page metadata naming plane.so  | `apps/admin/app/(all)/(dashboard)/sidebar.tsx`, `apps/admin/app/root.tsx`                                                                                                                                                            | "Back to" the organization's name                        |

**FR-01.7.** Org admins set the help menu links and the Home shortcuts on the branding page (Workspace settings, General). Each has a title in one or both languages and an address. An empty list hides the group.

**FR-01.8.** The list above was built by searching the source for Plane's sites, plan names and these phrases. It is a starting list, not proof. The automated check that FR-01.8 asks for should fail on any address outside an allow list and on the words "upgrade", "Pro", "Business", "Enterprise", "Star us" and "What's new" in rendered text, in both apps, so that an upstream merge cannot bring a promotion back unnoticed.

## 8. Screens

Each screen names the Plane page it extends, then only what is added. Pictures are in the mockup under the section number given. States use the words of [voice.md](voice.md).

### 8.1 The start page: the overview of Your work (FR-29.4, 11.1, 11.4, 13.7, 14.1, 01.7, 38.6) · structure picture, screen 1

Plane's Home is gone; the app opens on the first tab of Your work (TK-402). The picture shows it in every combination. In words only what it cannot show:

- **Main column:** up to three counters (decisions to make, requests to resolve, tasks due today; one that can never apply is absent), then "Assigned to me" and "My teams" with their first rows and "See all".
- **Side column:** "What do you need?" (the request search with the six most used types), "Personal tasks" (today and overdue, with tick boxes and "Only you"), then Plane's widgets "Quick links" and "Recent" and the organization's shortcuts. Plane's "Manage widgets" orders and hides the blocks of this column.
- **Empty, first visit:** the counters are absent, "Assigned to me" says "Nothing is assigned to you." and the side column leads with "What do you need?". **Loading:** each block has Plane's widget skeleton. **Error:** "Could not load this. Retry." inside the block; the others still work.
- **Phone:** one column: counters, What do you need?, Assigned to me, My teams, Personal tasks, the rest.
- **Chosen:** one start page that is the person's own work. **Rejected:** Home beside Your work, because the two listed the same things under two names.

### 8.2 New work item window (FR-09.3, 11.2, 11.3, 11.5, 11.7, 12.4, 18.2, 29.1) · mockup 5

Extends Plane's window. One window creates a work item, a request or a personal task.

- **The picker.** Plane's project chip opens a searchable list in three groups: Projects, Requests (types by department, each with "IT, up to 3 approvals"), and "Only for you" with Personal task. It opens on the group that matches the page the person is on. A person with no projects sees no Projects group.
- **A request type is chosen.** The title of the window becomes "New request". Two chips show department and type. The body shows the type's questions from the FormRenderer in place of the description, with help links above them (FR-18.2). Plane's property chips are replaced by two blocks: "What happens after you send", which is the route for this request with the people named where they are known (FR-12.4), and "Who will be able to read this" (FR-11.7). The footer has "Save draft" and "Send request". "Create more" is not shown.
- **Conditional questions** appear in place when their condition is met. Required questions have an asterisk and are checked on Send, with the message under the field and focus on the first one.
- **Personal task is chosen.** Title, an optional note, due date, repeat. One line says "Only you can see this." Save.
- **States.** Sending: the button reads "Sending…" and is disabled; a second press does nothing (FR-11.5). Sent: the window closes and a toast says "Request IT-142 sent. Waiting for Mona Aziz." with "Open". Failed: the window stays, the answers stay, and a line above the footer says "Not sent. Check your connection and send again." A type that was closed while the form was open: "This request type is no longer open. Your answers are saved as a draft."
- **Phone.** The window is full screen, one column; the two blocks are collapsed rows above the footer.

### 8.3 Your work (FR-29, 12.7, 12.8, 13.3, 14.1, 16, 25.3, 38.6) · mockup 2 and 12; structure picture, screens 1 and 5

Extends Plane's profile page on the person's own address. New tabs use Plane's list layout, with its layout switch, filter and Display controls in the header. Every row opens Plane's peek view, so reading and deciding never leaves the list.

| Tab                                 | Rows                                                                       | Groups                                                                        | Row content                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                               | Empty                                                 |
| ----------------------------------- | -------------------------------------------------------------------------- | ----------------------------------------------------------------------------- | --------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- | ----------------------------------------------------- |
| Overview                            |                                                                            |                                                                               | The start page, 8.1                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                       | See 8.1                                               |
| Assigned to me                      | Plane's tab "Assigned"                                                     |                                                                               | Unchanged                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                 | Plane's                                               |
| My teams                            | What waits for the person's teams (8.28)                                   | One per team                                                                  | As Assigned to me and To resolve, with "Take it" and "Join"                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                               | "Nothing waits for your teams."                       |
| Personal tasks                      | The person's own tasks (FR-29.1)                                           | Overdue, Today, Next 7 days, Later, No date, Done; or the priorities; or none | Tick box, title, signs for a repeat and a coming reminder, checklist count, due date, priority. The tick box on a task that repeats adds the next one. A click opens the task at the side with Plane's property rows: due date, priority, reminder (a day, then a time), repeat (daily to yearly, every how many, which days). Its menu has "Move to a project", which asks for the project and says who will see the task and that it cannot be made personal again. Plane's add row at the end of each group that says what a new task gets: Today, Next 7 days (tomorrow), Later (in 8 days), No date, or the priority. As a board, each group is a column, and a card dropped on it gets the same. Plane's layout switch (list, board) and Display menu stand in the header and set "Group by" (due date, priority, none), "Order by" (due date, priority, last created, title) and "Show done tasks". A line under the tabs: "Only you can see your personal tasks. Managers and org admins cannot." | "Nothing here yet. Add a task only you can see."      |
| My requests                         | Requests the person sent                                                   | Needs your answer, Under way, Closed                                          | Code, title, status with the step in words, who has it. "Needs your answer" rows carry their buttons. A link "2 drafts" opens the Drafts tab.                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                             | "You have not sent a request yet." with "New request" |
| To resolve                          | Requests assigned to the person, then unassigned ones in their departments | Assigned to you, Unassigned in {department}                                   | Status, requester, time target, priority, and Take on unassigned rows                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                     | "Nothing to resolve."                                 |
| Approvals                           | Steps waiting for the person, oldest first                                 | Waiting for your decision, For {person}, on leave until {date}                | Requester, the step as a small route and words, how long it has waited. No decision buttons in the row. A "Decided" filter shows past decisions.                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                          | "No decisions waiting."                               |
| Drafts                              | Plane's drafts and request drafts (8.6)                                    |                                                                               | Plane's draft rows                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                        | Plane's                                               |
| More: Created, Subscribed, Activity | Plane's tabs, behind one tab "More"                                        |                                                                               | Unchanged                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                 | Plane's                                               |
| Time (M6)                           | The week's logged time                                                     |                                                                               | TimesheetGrid                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                             | "No time logged this week."                           |

- **Deciding.** The peek view shows the request (8.4) with the DecisionBar pinned to its bottom edge. After a decision the next row opens, and a toast says what was recorded. When the list is done: "No decisions waiting."
- **Counts.** Approvals and To resolve show a count in the tab. The sidebar's Your work shows their sum plus confirmations.
- **Another person's page.** The private tabs are absent. Org admins and the person's managers see an Access tab with the AccessExplainer (8.12).
- **Loading:** Plane's list skeleton. **Error:** "Could not load this list. Retry." **Stand-in:** a banner on Approvals while the person is on leave: "You are on leave until 24 Dec. Omar Khalil decides for you." with "End leave".
- **Chosen:** tabs in Your work with the peek view. **Rejected:** a mail-style page with a list and a reading pane, because the peek view already is that.

### 8.4 A request in the item page and peek view (FR-04.6, 04.10, 11.3, 11.4, 12, 13, 15, 16, 18.3, 25.1) · mockup 4

Extends Plane's work item page. The peek view shows the same blocks in one column, with the route running downward.

| Block, top to bottom  | Plane's part                                   | What a request shows                                                                                                                                                                                                                                    |
| --------------------- | ---------------------------------------------- | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| Breadcrumb            | Project, Work items, code                      | Department, Requests, code                                                                                                                                                                                                                              |
| Title                 | Editable title                                 | The same. Read-only after sending, except for the requester while changes are requested.                                                                                                                                                                |
| Property row          | State, priority, assignee, start, due          | Status with icon and words, priority, the team and the resolvers or "Nobody has taken it" (8.28), sent date, needed-by date. Cells size to their text and wrap.                                                                                         |
| Route                 | None                                           | ApprovalRoute in a bordered panel, with the status sentence above it (section 4). Across at 640 px or more, downward below that.                                                                                                                        |
| Description           | Rich text                                      | The answers of the form as labels and values, attachments as file chips. Under it one line: "Answers cannot be changed while approvers decide."                                                                                                         |
| Toolbar               | Add sub-work item, relations, link, attachment | "Create a linked task" opens the New work item window with the request linked. Relations, link and attachment stay.                                                                                                                                     |
| Activity and comments | Tabs All, Activity, Comments; comment box      | Lines for sent, each decision with its reason, sent back, taken, resolved, reopened. The comment box gains "Private note", visible to resolvers and managers only, marked with a lock and a tinted background.                                          |
| Properties panel      | Details, Project structure, meta lines         | Request type, Department, Requester; Time targets: Respond and Resolve as sentences with the TimeTargetMeter; "Who can read this" as a list of people and roles, ending with "Org admins cannot read it." or the opposite; "Sent by" in the meta lines. |
| Bottom edge           | None                                           | DecisionBar for the current approver. For the requester of a resolved request: "Is it fixed?" with "Yes, close it" and "Reopen", then the rating (FR-18.3).                                                                                             |

- **By person.** Requester: Cancel request in the page menu, Edit and send again while changes are requested. Approver and, once a step is handed over, its alternative (8.27): DecisionBar. Resolver: the status cell is Plane's state dropdown with the department's working statuses, plus Take it or Join, Assign, Resolve. Manager: also Reassign and Give to a team. A Reader of the type reads and comments. Each sees at most two actions that are theirs.
- **DecisionBar.** "Your decision on step 2, IT budget. It is final and is recorded with your name." Reject, Send back, Approve. Approve is the main button at the end edge. Reject and Send back open a reason field in the bar and a confirm button that names the action, "Reject request". Approve has no confirmation (section 14, conflict 2). Deciding for someone on leave shows "You decide for Omar Khalil."
- **States.** Loading: Plane's item skeleton, route as grey stops. Error: Retry. No access and not found: the same not-found page. Decided by someone else while open: the bar is replaced by "Omar Khalil approved this step a moment ago." Emergency access (FR-04.11): read-only, with a banner that stays (8.13).
- **Chosen:** Plane's item page. **Rejected:** a request page of our own, because comments, activity, attachments, links, the peek view and keyboard shortcuts would all be built twice.

### 8.5 A department's Requests page (FR-13.3, 13.4, 13.5, 13.9, 13.10, 15.5) · structure picture, screen 4

One row "Requests" under each department in the sidebar, with the number of open ones. The page uses Plane's work item page header and list rows; the board, table and calendar follow when the queue store adapter exists (`design.md` 8.4).

- **One-press filters** in the header, each with its number: All, Waiting for approval, Open, In progress, Resolved, Late. They are Plane's filter chips, preset; the filter bar stays for everything else.
- **A row:** code, title, the type with its icon, then chips: the status with the approval step in words ("Step 2 of 3 · IT budget · waiting for Huda Al-Sayed · 2 days"), requester, team and resolvers with "Take it" when nobody has it, the time target ("6h left to respond", "Late by 1h 20m" in the danger colour with a filled icon, "Paused", "Target met"), priority.
- **Grouping** is by status by default. Display offers type, team, resolver, priority and requester.
- **Header:** "New request" opens the window on this department's types.
- **No add row.** A request always starts from a request type.
- **Who sees what:** the page lists what the person may open as resolver, reader or manager of each type; other requests are absent and not counted. Somebody who is only the requester or an approver finds those requests in Your work.
- **States.** Empty: "No requests here." Empty under a filter: "No requests match." with "Clear the filter". Loading: Plane's list skeleton. Error: "Could not load the requests. Retry."

### 8.6 Drafts (FR-11.5)

Plane's Drafts page lists request drafts beside work item drafts. A request draft shows its type as the first chip and opens the New work item window on that type. `design.md` version 1.2 keeps request drafts out of this page; section 15 lists that difference.

### 8.7 Inbox (FR-14.1 to 14.4)

Plane's notifications page shows request and approval notices in the same list as work item notices. A notice reads as a sentence: "Sara Haddad sent IT-142 and it needs your approval." It opens the peek view. Notices that need an action stay bold until the action is done, not until they are read. The filter row gains "Requests and approvals". The mail for the same event links to the same address.

### 8.8 Command menu (FR-32.4, 32.11) · mockup 8

Extends Plane's menu. Create gains "New request" (N then R) and "New personal task" (N then T). Navigate gains "Go to approvals" (G then A) and "Go to a department". One command, "Ask the assistant" (O then A), appears when AI is on, and typed text can be sent to the assistant (9.4). "New workspace", "Open a workspace" and the help commands that open Plane's sites are removed. Search results include requests the person can open, by code and title.

### 8.9 Analytics: Workload (FR-26)

A tab of Analytics for managers. The WorkloadGrid shows people by days or weeks, each cell with hours as a number and a fill. Over capacity has a danger outline and the text "9h of 8h". Work the viewer cannot open is one grey row, "Other work", without details. The dashboard tab is 8.19.

### 8.10 Request type builder (FR-04.9, 07.3, 09, 12.1 to 12.3, 12.9, 15.1, 15.6, 18.1)

**Lives in:** a request type and an issue type are places of the sidebar's tree (3.1); "Open the builder" in their menu opens this page. New page 1 in section 6.1.

**Version 2.0.** The drawing below is of version 1. Two tabs changed. **Approval:** each step also has an alternative, a time target and the switch "Hand over when late" (8.27); "Remind after, escalate after" is replaced by the time target. **People:** the four lines "Who can request", "Who resolves", "Who can also view" and who builds are roles on the type and open the window "People and roles" (8.26); a team stands where the drawing says "Group". The picture is screen 3 of the structure mockup.

```
Requests > IT > Request types > New device            Draft of version 4      [Preview] [Publish]
Name  [ New device        ] (EN | AR)   Icon (laptop)   Category (Request v)
( Form | Approval | People | Time targets | Help links | Settings )

Form tab:
Add a question     | Section: About the device                  | Question
 Text              |  :: Device *            choice             |  Label (EN | AR) [ Estimated price ]
 Number, Money     |  :: Estimated price *   money              |  Help text       [                 ]
 Date              |  :: Needed by           date               |  [x] Required
 Choice, Labels    | Section: Why                               |  Show only when
 Person, File ...  |  :: Reason *            long text          |   [ Device ] [ is ] [ Laptop ]  + condition

Approval tab:
 1  Manager approval    Who: [Requester's manager]              Rule: (o) Everyone must approve ( ) Any one decides
 2  IT budget           Who: [Huda Al-Sayed]                    Remind after 2 days, escalate after 4
 3  Finance             Who: [Group: Finance approvers]         Rule: Any one decides
                        Only when: Estimated price is above 1,500 USD
 [+ Add a step]         With no steps, requests open in the queue straight away.

People tab:
 Who can request     [ Everyone ]
 Who approves        Requester's manager; Huda Al-Sayed; Finance approvers   (set on the Approval tab)
 Who resolves        [ Group: IT support ]
 Who can also view   [ + Add people, groups or departments ]
 [ off ] Org admins can read these requests
         Org admins see only counts unless this is on. Turning it on affects requests sent from then on.
```

- **Chosen:** tabs, one per question a manager asks, with the form as a three-pane builder and the chain as an ordered list. **Rejected:** a flowchart canvas for the chain, because a chain is strictly in order (FR-12.1) and a list tells the truth with less to learn. **Rejected:** one long settings page, because it buries the chain.
- Preview opens the form as a requester would see it, with a language switch. Publish opens a checklist dialog; it refuses with "Add at least one resolver before publishing." when nobody holds the Resolver role for the type, here or from above (FR-09.7), and warns when a text has no Arabic or English. After publishing: "Published as version 4. Requests already sent keep version 3."
- Below 768 px the builder is read-only, with the line "Open this on a larger screen to edit."
- **Empty:** a new form shows "Add your first question from the list." **Loading:** skeleton panes. **Error:** unsaved changes stay in the page with "Not saved. Try again." **No access:** not-found page.

### 8.11 Audience picker (FR-03.5)

**Lives in:** every share, step and visibility setting. A component, not a page.

```
Who can request
[ (people) Everyone  x ] [ (group) IT support · 6  x ] [ type a name ...            ]
 +------------------------------------------+
 | Everyone                                 |
 | People                                   |
 |  (SH) Sara Haddad      sara@...          |
 | Groups                                   |
 |  (group) Finance approvers · 4 people    |
 | Departments                              |
 |  (dept) Facilities · 12 people           |
 +------------------------------------------+
```

- A combobox with multiple selection. Results are grouped by kind; each chip shows its kind by icon and its size by number. Selecting a chip's count opens a popover that lists the members. Arrow keys move, Enter adds, Backspace on an empty field removes the last chip.
- **Chosen:** one field for every kind. **Rejected:** tabs for people, groups and departments, because the person would have to know the kind before searching.
- The same component is used for the four lists of a request type, shared views, dashboards, grants and step approvers. In a step it also offers the two roles "Requester's manager" and "Department manager" (FR-12.2).
- **Empty:** "Nobody yet." **No match:** "No person, group or department matches 'xyz'." **Loading:** a spinner in the list after 1 second. **Error:** "The list did not load. Try again." Deactivated people are not offered.

### 8.12 "Why does this person have access" (FR-04.5, 11.7)

**Lives in:** the Access tab on a person's Your work page, and "Who can read this" on a request.

```
Access                                                     [x]
Person [ Lina Mansour v ]     Place [ IT department v ]
Lina can: read and resolve requests, write private notes.
Because:
 1  Resolver in the IT department
    through the group "IT support", added by Huda Al-Sayed on 3 Nov 2026
 2  Viewer in the IT department
    through "Everyone in HR", granted by Omar Khalil on 12 Sep 2026
[ Change access ]
```

- A drawer, opened from a person's row, a share menu, or "Who can read this" on a request. For a single request it lists item-level reasons too: requester, approver of step 2, stand-in for Omar Khalil, listed viewer, department manager, shared with org admins, emergency access until a time.
- **Chosen:** a sentence per reason with the path through a group or department. **Rejected:** a permission matrix, because it answers "what" but not "why".
- **Empty:** "Lina has no access to the IT department." **Loading:** skeleton lines. **Error:** Retry. **No access:** the drawer is offered only to people who may manage access in that place.

### 8.13 Org admin overview and emergency access (FR-04.7, 04.8, 04.11, 04.12)

**Lives in:** Analytics, Overview tab, for org admins who cannot open the items. Emergency access opens from the audit log.

```
Analytics > Overview, for an org admin
Requests, counts only                                   You see numbers, not content.
Department   Request type        Waiting  Open  In progress  Resolved   Older than 7 days
IT           New device              5      3        4          21             2
IT           Something is broken     0      6        9          64             1
HR           Leave                   3      0        2          38             0
Projects
Name               Managers        Tasks
Website renewal    Mona Aziz         86
Open one item with emergency access   [ IT-142      ] [ Continue ]

+-- Open IT-142 with emergency access? --------------------------------+
| You will be able to read IT-142 for 24 hours.                        |
| The IT department managers are told now, with your name and reason.  |
| This is recorded in the audit log and cannot be removed.             |
| Reason * [                                                         ] |
|                                   [ Cancel ]  [ Open for 24 hours ]  |
+----------------------------------------------------------------------+
```

- The overview has no links into requests or tasks, no names of requesters, and no breakdown finer than the columns above. Numbers are plain text, not links.
- **Chosen:** emergency access starts from a number the admin already knows, here or from an audit log entry. **Rejected:** a browsable list of items with an "open" button each, because a list of titles is content.
- The opened item is a read-only page with a danger Banner that stays: "Emergency access. You can read this until 18 Dec, 14:05. Reason: …" and End access now. Personal tasks have no number and no such path (FR-29.2).
- When an admin gives themselves access through a role, group or department, the save dialog says before saving: "This gives you access to IT requests. The IT department managers will be told." (FR-04.12).
- **Empty:** "No requests yet." **Loading:** skeleton table. **Error:** Retry. Unknown number, or a number the admin may already open: "No item with that number needs emergency access." **No access:** the page exists only for org admins.

### 8.14 Branding with preview (FR-01)

**Lives in:** Workspace settings, General. Plane's page, changed.

```
Workspace settings > General                                   [Discard] [Save]
Product name   [ OrgDesk          ] (EN | AR)    | Preview   ( Sign-in | Navigation | Email | PDF )  (Light | Dark)
Logo, light    [ Upload ]  logo.svg  x           | +--------------------------------------------+
Logo, dark     [ Upload ]                        | | [band] (logo) OrgDesk |  Sign in to OrgDesk |
Browser icon   [ Upload ]                        | |                       |  [ Continue with G ]|
Main colour    [ (swatch) #F5B400 ]              | +--------------------------------------------+
 (/!\) This colour is too light for white button text (1.8 to 1).
       Buttons and links will use #906800 instead.
       [ Use #906800 as the main colour ]   [ Keep #F5B400 ]
Support contact [ support@example.org ]
The About page always shows the licence and a link to the source code.
```

- **Chosen:** form at the start side, live preview at the end side, four preview tabs for the four places FR-01.2 names. **Rejected:** a preview in a dialog after Save, because FR-01.3 asks for it before saving and colour needs to be judged while it changes.
- Without a logo the preview shows the product name as text. An SVG with scripts is refused: "This SVG contains scripts and cannot be used. Export it again without scripts, or upload a PNG."
- **Empty:** defaults are shown as values, not as blanks. **Loading:** skeleton form. **Error:** "Not saved." with the reason; the form keeps its values. **No access:** org admins only.

### 8.15 Email relay (FR-30, FR-14.6, NFR-09)

**Lives in:** the page "Email" of the workspace settings (`apps/web/orgdesk/email/`).

```
Settings > Email                                                                [Save]
Server *        [ smtp.example.org      ]      Port * [ 587 ]
Security        (o) TLS  ( ) SSL  ( ) None
Username        [                       ]  optional
Password        [ ••••••••  saved ]  Enter a new one to replace it.
Sender address* [ no-reply@example.org ]      (the name is the product name)
Send a test email   Send to [ me@example.org ] [Send test]
+-- Test result ------------------------------------------------------------------+
| (x) The relay refused the sign-in. Check the username and password.             |
|     Details: 535 5.7.8 Authentication failed                                    |
+---------------------------------------------------------------------------------+
Emails not delivered                                                   [Retry all]
To                     Reason
lina@example.org       Mailbox full.                                             [Retry]
Invitation             From 17 Dec 10:41, tries: 3. Next try: 11:41.
```

- The fields and their order match Plane's console form (`apps/admin/app/(all)/(dashboard)/email/email-config-form.tsx:64-108`, test dialog at `test-email-modal.tsx:36`), so the two read as one design. Server and port inputs stay left to right in Arabic.
- The password is never shown or sent back; the field shows only that one is saved (FR-30.4). If the server's secret key changed: "The saved password can no longer be read. Enter it again."
- **Chosen:** test result inline under the form with the relay's reply in plain words and the raw reply as a detail. **Rejected:** a toast, because the admin needs the text while fixing the setting.
- **Empty:** no relay yet shows a Banner: "Email is not set up. Until it is, copy invitation links and send them yourself." The failure list says "Every email was delivered." **Loading:** skeleton. **Error:** per field. **No access:** org admins only.

### 8.16 Custom field editor (FR-08, FR-07.3)

**Lives in:** Project settings, Custom fields. New page 2.

```
+-- New field --------------------------------------------------------------+
| Type      ( Text | Long text | Number | Money | Date | Date and time |     |
|            Dropdown | Labels | Person | Checkbox | Rating | Progress |      |
|            Link | File | Relation | Formula )                               |
| Name *    [ Estimated price ] (EN | AR)        | Preview                    |
| Help text [                 ] (EN | AR)        |  Estimated price *         |
| Used in   [ IT department v ]                  |  [ 0.00        ] USD       |
| [x] Required     Default [        ]            |                            |
| Who can see it   [ Everyone with access v ]    |                            |
| Who can edit it  [ Resolver, Department manager ]                           |
|                                              [ Cancel ]  [ Add field ]      |
+-----------------------------------------------------------------------------+
```

- A dialog. The type list is a radio group; the right side previews the input as it will appear. Dropdown and Labels add a sortable list of options with a colour each. Formula switches the lower half to the formula editor.
- **Chosen:** one dialog with a live preview. **Rejected:** a separate page per field, because fields are created in runs while building a form.
- Deleting a field with values asks through a confirm dialog: "Delete 'Estimated price'? 214 items have a value. The field is hidden now and removed for good after 30 days." Changing a type that would lose values is refused in place: "A Number field cannot become a Date field, because 214 values would be lost."
- **Empty:** the field list says "No custom fields yet. Add one to hold what your department tracks." **Loading:** skeleton rows. **Error:** per field. **No access:** the Add button is absent; restricted fields are simply not listed.

### 8.17 Formula editor (FR-19.6)

**Lives in:** the custom field editor.

```
Formula
+-------------------------------------------------------------------------+
| IF( [Spent] > [Budget], "Over", ROUND([Spent] / [Budget] * 100, 0) )    |
+-------------------------------------------------------------------------+
 (x) Column 22: "Over" is text, but the other result is a number. Both results of IF must be the same kind.
Fields  [Spent] [Budget] [Due date] ...        Functions  IF  AND  OR  ROUND  TODAY  WORKDAYS  CONCAT ...
Try it on  [ PRJ-12 Website renewal v ]        Result: (none yet)        Result kind: Number
```

- The input is always left to right. Fields appear as chips and are inserted from the list or by typing `[`. The check runs 300 ms after typing stops; the message names the place and says what to change, in words, and is tied to the input for screen readers. A valid formula shows the result for the chosen sample item.
- **Chosen:** a text formula with help beside it, as people know from spreadsheets. **Rejected:** a block-based builder, because nested IF and arithmetic become slower to read and to write.
- Refusals in plain words: "This formula uses itself through 'Total cost'.", "Money in USD and EUR cannot be added." A result that is empty because of division by zero shows "Empty (divided by zero)", not 0.
- **Empty:** a ghost example. **Loading:** the result shows a spinner after 1 second. **Error:** as above. **No access:** fields the author may not see are not offered.

### 8.18 Nested filters and saved views (FR-10)

**Lives in:** Plane's filter row on every work item layout, and Views.

```
Filters                                                              [Clear] [Save as view]
( All of | Any of )
  [ Status      ] [ is any of   ] [ Open, In progress ]                              x
  [ Due date    ] [ in the next ] [ 7 ] [ days ]                                     x
  +- ( All of | Any of ) ----------------------------------------------------------- x
  |   [ Assignee ] [ is ] [ Me ]                                                     x
  |   [ Assignee ] [ is in ] [ My department ]                                       x
  |   [+ Condition]
  [+ Condition] [+ Group]
```

- Plane's filter row of chips stays for the common case of conditions joined by "and". "Advanced" opens this panel, which is the same `ConditionBuilder` used for form conditions, step conditions, automation and card filters. A group is a bordered region with a segmented control; depth is limited to three.
- The condition list depends on the field type. Dates offer relative ranges; people offer "Me" and "My department".
- **Chosen:** indented groups with a switch per group. **Rejected:** a typed query language, because most managers will never learn one.
- Save as view asks for a name, the layout and who it is shared with (AudiencePicker), and says: "Sharing a view does not give anyone access to the items in it."
- **Empty:** "No filters. Everything you can open is shown." A view using a deleted field opens with a Banner: "The field 'Cost centre' was deleted. That condition is ignored." **Loading:** results keep their last state at reduced opacity. **Error:** Retry. **No access:** restricted fields are absent from the field list.

### 8.19 Dashboard and card editor (FR-20)

**Lives in:** Analytics, Dashboards tab. Mockup 7.

```
Dashboards > Requests overview                               [Refresh] [Export PDF] [Edit]
[ Dates: Last 30 days ] [ Department: All I can open ] [+ Add filter]      Updated 2 minutes ago
(lock) Totals count only the requests you can open.
+ Open requests + + Average time  + + Time targets  + + Average rating +
| 46            | | 2.4 working d | | 91%           | | 4.5 of 5       |
| v 8 fewer     | | v 0.3 faster  | | v 2 points    | | ^ 0.2 higher   |
+---------------+ +---------------+ +---------------+ +----------------+
+ Opened and resolved each week ------------+ + Approved spend by department  USD +
|  -- Opened  -- Resolved                   | | IT          ========== 48,200     |
|  (line chart, end labels)                 | | Facilities  =====     21,500      |
|  Show as a table                          | | HR          ==         9,800      |
+-------------------------------------------+ +-----------------------------------+

Card editor (a drawer at the end side, with the card live behind it):
 Type       ( Number | Bar | Line | Pie | Table | Progress | Text )
 Source     [ Requests v ]
 Calculate  [ Average v ] of [ Time to resolve v ]      [+ Combine with a second calculation]  ( ÷ − + × )
 Group by   [ Week v ]
 More filters (this card only)   [+ Condition]
```

- **Chosen:** a 12-column grid; filters in one row above all cards; a card with its own extra filter shows a "Filtered" chip in its header that states the filter. **Rejected:** filter controls inside each card, because numbers on one page must be comparable at a glance.
- Selecting a number, bar or point opens a drawer listing the items behind it (FR-20.8). Every chart offers "Show as a table" and CSV export from its menu.
- Cards are moved and resized by dragging, and also from the card menu ("Move", "Resize", then arrow keys), so no action needs a drag.
- The left-out note is a neutral line with a lock icon (FR-20.10). It appears whenever the dashboard or a card covers a department or project where the person cannot read everything. It never gives a number and does not depend on the data, because either would reveal that hidden items exist (`design.md` section 15, conflict 3). A person never sees a total they could not rebuild from items they can open.
- **Empty:** "This dashboard has no cards yet. Add the first one." A card with no data: "Nothing matches these filters." **Loading:** on first load, skeleton cards; on refresh, cards keep their last picture at reduced opacity. **Error:** per card: "The field 'Cost centre' was deleted. Choose another field." or "This card took too long. Narrow its filters." **No access:** not-found page.

### 8.20 Gantt (FR-22)

**Lives in:** Plane's timeline layout.

```
Website renewal > Timeline                 ( Day | Week | Month | Quarter )   [Baseline: 1 Dec v] [Today]
Task                      | Dec 14        Dec 21        Dec 28        Jan 4
v Design                  | [======60%======]
    Wireframes            | [==100%==]--+
    Visual design         |             +->[=====40%=====]          (late: outlined in danger, alert icon)
<> Design sign-off        |                               <>
  Task you cannot open    |                    [/////////]
No dates (2)              |                 |  today
```

- Extends Plane's timeline (`apps/web/components/gantt-chart/root.tsx:40`), which has week, month and quarter views, tints today's column, and already carries an `enableDependency` switch with nothing behind it in this edition (`apps/web/components/gantt-chart/chart/main-content.tsx:48`). Day view, dependency lines, milestones, baselines and a today line are added. A baseline shows as a thin bar under each task. Late tasks have a danger outline and an alert icon with the text "Late by 3 days" in the tooltip and the task list.
- A dependency is drawn by dragging from a task's end handle, or from the task menu ("Add dependency", then type and delay), so no action needs a drag. A link that would form a loop is refused: "This would make 'Design' depend on itself."
- Moving a task opens MoveImpactDialog before anything changes: "Moving 'Wireframes' by 3 days also moves 4 tasks." with the list and Move all, Move only this task, Cancel.
- **Chosen:** time runs left to right in both languages, with the task list on the start side. **Rejected:** mirroring time in Arabic, see section 2.7 rule 10.
- Below 768 px the timeline is read-only and opens in week view. **Empty:** "No tasks have dates yet. Give a task a start and an end to see it here." **Loading:** skeleton bars. **Error:** Retry. **No access:** a task in a project the person cannot open shows as a hatched bar labelled "Task you cannot open", with no title, people or link (section 14, conflict 9).

### 8.21 PDF report builder (FR-23, FR-07.5)

**Lives in:** a window opened from a project's page menu, "Report".

```
Website renewal > Reports > New report                                     [Create PDF]
Report     (o) Plan  ( ) Progress                  | Preview, page 1 of 6   ( A4 | Letter ) ( Portrait | Landscape )
Dates      [ 1 Dec 2026 ] to [ 31 Jan 2027 ]       | +------------------------------------+
Language   ( English | العربية )                   | | [brand band]  (client logo)        |
Client     [ Northwind Trading v ]  [x] Show logo  | | Website renewal                    |
Sections   [x] Milestones  [x] Timeline            | | Plan, 1 Dec 2026 to 31 Jan 2027     |
           [x] Tasks                               | +------------------------------------+
Fields     [x] Status  [x] Due date                |
Leave out unless ticked:                           |
           [ ] People's names  [ ] Costs  [ ] Private notes
Earlier reports
 Progress, November     Mona Aziz    2 Dec 2026    [Download]
```

- **Chosen:** options at the start side, a paper-shaped preview at the end side that updates as options change. **Rejected:** a wizard, because the manager compares options against the page.
- A plan report offers Milestones, Timeline and Tasks. A progress report offers Status, Completed, Upcoming, Risks and chosen dashboard cards (FR-23.1).
- Names, costs and private notes are off by default and grouped under their own heading (FR-23.3). Create PDF starts a background job; a toast says "Preparing the report. We will tell you when it is ready." and a notification links to the file (FR-23.6).
- The PDF itself: a cover with the brand band, the product logo and the client logo; page headers with project and date; tables in the type scale of section 2.5 at print sizes; a timeline that repeats task names on each page; Arabic reports mirror the page with the timeline still running left to right.
- **Empty:** "No reports yet." **Loading:** the preview shows a skeleton page. **Error:** "The report could not be created. Try again." with the job kept in the list as Failed. **No access:** not-found page; money options are absent for people who may not see money (FR-27.4).

### 8.22 People and invitations (FR-02, FR-03, FR-04.5)

**Lives in:** Workspace settings, Members. Plane's page, changed.

```
Workspace settings > Members                                       [Import CSV] [Invite people]
( People 248 | Invitations 6 | Deactivated 12 )      [ (search) Name or email ]
Name              Email                 Manager        Departments     Roles                 Last seen
Sara Haddad       sara@example.org      Omar Khalil    Design          Member                today      ...
Huda Al-Sayed     huda@example.org      Mona Aziz      IT              Department manager    today      ...

+-- Invite people -----------------------------------------------+
| Email *       [ new.person@example.org                       ] |
| Manager       [ Omar Khalil v ]                                |
| Departments   [ Design x ]        Groups  [               ]    |
| Roles         [ Member in Design x ]                           |
| The link works for 7 days.            [ Cancel ] [ Send invitation ] |
+----------------------------------------------------------------+
```

- A row's menu has: Why does this person have access, Change manager, Set leave and stand-in, Deactivate. Invitations show their expiry and offer Copy link, Send again and Cancel. Copy link is the route when email is not set up (FR-30, edge case).
- Deactivate opens a dialog that says what happens and how much depends on the person (FR-02.6): "4 open requests and 2 approvals depend on this person. The managers of each department see which ones." It names no request (`design.md` 4.3). What the organization cannot do without, such as its last org admin, is refused there with the reason. The tab Deactivated has Reactivate.
- A manager choice that would make a loop is refused in the field: "Sara Haddad already reports to Lina Mansour, directly or through others."
- **Chosen:** a table with three tabs. **Rejected:** an organization chart as the main view, because admins search by name far more often than they browse the tree.
- **Empty:** Invitations: "No open invitations." **Loading:** skeleton rows. **Error:** CSV import shows a preview with a problem list before anything is saved: "Row 14: 'hr-team' is not a group." **No access:** org admins only. Department managers get the same table limited to their department's members (FR-03.4).

### 8.23 Other screens

**Lives in:** as each row says.

Each row names the Plane page it extends or the new page it is. The layout decision is in the last column.

| Screen                                | FR                  | Built from                                                                                            | Decision                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                 |
| ------------------------------------- | ------------------- | ----------------------------------------------------------------------------------------------------- | ---------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| Sign-in                               | 01.2, 05            | Sign-in template with brand band                                                                      | Two panes: the band with logo, name and support contact; the sign-in buttons. Refusals say what to do: "This Google account is not on example.org. Use your work account." and "You have not been invited yet. Ask {support contact}."                                                                                                                                                                                                                                                                                                   |
| Departments and teams                 | 03                  | New page in Settings; propel Table, AudiencePicker                                                    | See 8.31. Deleting a team in use is refused with the list of places that use it.                                                                                                                                                                                                                                                                                                                                                                                                                                                         |
| Roles and access                      | 04.1 to 04.4, 04.14 | New page in Workspace settings                                                                        | A role is a checklist of permissions grouped by area. A grant row reads as a sentence: "IT support are Resolvers in the IT department." For everyone except org admins, permissions the person lacks are disabled with the reason. Org admins are the one exception (`design.md` section 15, conflict 1); when they grant themselves access the dialog of section 8.13 appears.                                                                                                                                                          |
| Audit log                             | 06                  | New page in Workspace settings; propel Table, Plane's filter row                                      | Columns: when, who, what, where from, before and after. Items appear as codes only. For an item the admin cannot open, the row shows the time, action, department and code, and hides who acted and the details (`design.md` section 15, conflict 2). "Open" is offered only if the admin may open the item, otherwise "Open with emergency access". Export from the header. No edit or delete control exists.                                                                                                                           |
| Sign-in methods                       | 05.6, 05.7          | Plane's Authentication page of the admin console (`apps/admin/app/(all)/(dashboard)/authentication/`) | In workspace settings, page "Sign-in". One card per method with a switch; a switch that cannot be used says why beside it. Google's card holds client ID, client secret (never shown), approved domains, the callback address with Copy, and "Test", which opens Google in a window of its own and shows the result on the page. Password has no test button: switching it on runs its test. Saving other settings switches Google off, and the form says so first. Switching a method off asks first. The last working method stays on. |
| Background jobs                       | NFR-09, 14.6        | propel Table                                                                                          | Failed jobs with Retry. A banner in Workspace settings shows while any job keeps failing.                                                                                                                                                                                                                                                                                                                                                                                                                                                |
| Notifications, and Leave and stand-in | 14.2, 14.3, 16.1    | Plane's notifications page (`apps/web/components/workspace-notifications/root.tsx:30`); Settings page | Notification switches are grouped as "Needs your action" (always on, disabled) and "For your information". Leave is two dates and one person.                                                                                                                                                                                                                                                                                                                                                                                            |
| Automation rules                      | 17                  | Plane's Automations page with the condition builder                                                   | A rule reads top to bottom: When, Only if, Then. No approve, reject or skip action is offered (FR-17.5). Each rule shows its last runs and failures.                                                                                                                                                                                                                                                                                                                                                                                     |
| Help links                            | 18.1, 18.2          | Tab of the request type builder                                                                       | Rows of title (EN, AR) and an https address.                                                                                                                                                                                                                                                                                                                                                                                                                                                                                             |
| Rating                                | 18.3                | RatingInput on the request page                                                                       | Five stars as a radio group with the words "1 of 5" to "5 of 5", and an optional comment.                                                                                                                                                                                                                                                                                                                                                                                                                                                |
| Clients                               | 21                  | New page; Plane's item page layout                                                                    | Client page: projects with progress, contacts, past reports. Contacts are hidden from people without a project of that client. Archive, never delete, when projects exist.                                                                                                                                                                                                                                                                                                                                                               |
| Templates and recurring work          | 24                  | See 8.25                                                                                              | Moved to a section of its own with SRS 2.1. The repeat of a personal task stays as 8.3 describes it.                                                                                                                                                                                                                                                                                                                                                                                                                                     |
| Time tracking                         | 25                  | Timer on the item page, shown in the top bar while it runs; TimesheetGrid in Your work, Time tab      | One running timer, visible on every page. The timesheet is a week table of items by days. A timer left 12 hours stops and asks for the right time.                                                                                                                                                                                                                                                                                                                                                                                       |
| Workload                              | 26                  | Analytics, Workload tab; WorkloadGrid                                                                 | People by days or weeks; each cell shows hours as a number and a fill. Over capacity has a danger outline and the text "9h of 8h". "Other work" is one grey row without details.                                                                                                                                                                                                                                                                                                                                                         |
| Budgets and project health            | 27                  | Plane's Projects page, table layout                                                                   | One table of projects with health, progress, dates, budget and manager. Money columns are absent for people without permission. Changing health asks for a reason.                                                                                                                                                                                                                                                                                                                                                                       |
| CSV import and export                 | 28                  | CsvImportWizard; Plane's exporter (`apps/web/components/exporter/export-modal.tsx:47`)                | Three steps on one page: match columns, preview with problems, import. "Undo import" stays on the result for 24 hours.                                                                                                                                                                                                                                                                                                                                                                                                                   |
| About                                 | 01.5                | A dialog from the help menu                                                                           | Product name, version, licence (AGPL-3.0) and the source code link. Branding cannot hide it.                                                                                                                                                                                                                                                                                                                                                                                                                                             |

### 8.24 Meetings and the Calendly page (FR-33)

Added on 2026-12-17. Architecture and data are in `design.md` section 11.12. A Meeting is a work item, so it lives in Plane's work item places and adds one section to them. The only new page is a settings page, the eighth in the list of 6.1: Plane has no page for a connection to another product once Webhooks and Integrations are hidden (5.4).

**Lives in:** the page "Meetings" of the workspace settings (`apps/web/orgdesk/settings/meetings/`), after "AI"; Plane's "New work item" window, Properties panel, peek view, list, board, table and calendar layouts (`apps/web/orgdesk/meetings/`).

```
Settings > Meetings
Meetings booked in Calendly can become work items of the type Meeting in your projects.

Calendly
Connected as Mona Aziz since 17 Dec 2026.                    [Test the connection]  [Disconnect]
Personal access token   [ ••••••••  saved ]  Enter a new one to replace it.   [Replace token]
(i) Calendly was last read at 10:45. 38 meetings follow Calendly.                    [Read now]

Where booked meetings go                                              [Read the list again]
A booking of a linked event type becomes a Meeting in that project. Bookings of all other
event types are ignored, and nothing about them is kept.
Event type in Calendly        Owner            Project
Client kickoff                Sales team       [ Acme rollout       v ]
30 minute meeting             Sara Haddad      [ Not linked         v ]
Quarterly review              Omar Khalil      [ Key accounts       v ]   Switched off in Calendly
Changes on this page go to the audit log. Names and addresses of people who book never do.
```

- **The page before a connection** shows only the token field, the sentence that says what the token is used for, and "Connect". The sentence stands above the button, because consequences come before the action (`voice.md`).
- **Chosen:** the result of "Connect" and of "Test the connection" inline under the field, as on the Email page (8.15), with one fixed sentence per failure. **Rejected:** a toast, because the admin needs the text while creating a new token in Calendly.
- **Chosen:** one table of event types with a project select in each row. **Rejected:** a list of links with an "Add link" dialog: the admin would have to know the event types by heart, and an unlinked one would be invisible.
- **Linking asks first.** The dialog names who will see the participants and that the project's managers are told. Removing a link and disconnecting ask too, and say what stays.
- The project select uses Plane's project dropdown. It lists the projects the admin may name (`design.md` 11.12). Token field and event type names stay left to right in Arabic; names typed in Calendly use `dir="auto"`.
- **Empty:** no event types yet. **Loading:** skeleton rows. **Error:** the saved links with a line that Calendly could not be read. **No access:** the page is absent from the settings list.

**The Meeting in Plane's window and panel.**

```
+-- New meeting ------------------------------------------------------------+
| [ Acme rollout v ]  ( Work item | Meeting )                                |
| Kickoff with Acme                                                          |
| Description…                                                               |
| [State] [Priority] [Assignees] [Labels] [Start date] [Due date] …          |
| Meeting                                                                    |
| Starts *  [ 19 Jan 2027 ] [ 10:00 ]      Ends *  [ 19 Jan 2027 ] [ 10:30 ] |
| Place     [                    ]         Join link [ https://…          ]  |
| Participants   Lina Mansour  lina@acme.example  [Remove]   [Add a participant] |
|                                                [ Discard ]  [ Save ]       |
+----------------------------------------------------------------------------+

Properties                                   (item page and peek view)
…Plane's rows: State, Assignees, Priority, Start date, Due date…
Meeting
  Starts        Tue 19 Jan 2027, 10:00
  Ends          Tue 19 Jan 2027, 10:30        Times are shown in your time zone, Asia/Riyadh.
  Place         Zoom                          [Join]
  Hosts in Calendly   Sara Haddad, Omar Khalil
  Participants  Lina Mansour  lina@acme.example   > Answers
                Huda Al-Sayed  In your organization
  Booked in Calendly. Time, place and participants are changed there.
```

- **The switch** "Work item | Meeting" is a propel segmented control beside Plane's project chip. It shows when a project is chosen, and not for a request type or a personal task. With "Meeting" the window's title is "New meeting", and the block appears under Plane's property chips, where the custom fields of TK-205 are. Start and due date chips follow the block as the person types, so the window never shows two different days.
- **The inputs are those of the custom fields** (TK-203): date and time, link. The end starts 30 minutes after the start. Nothing here is a new component: the section is Plane's `IssueDetailSidebarGroup` with `SidebarPropertyListItem` rows.
- **A Meeting that follows Calendly is read-only in this section**, with the last line of the picture as the reason. Title, description, status, labels, assignees and comments stay editable.
- **Moved and cancelled** are one line each at the top of the section, with Plane's warning and danger text colours and an icon, never colour alone: "Moved in Calendly on 12 Jan. It was Tue 19 Jan, 10:00." and "Cancelled in Calendly on 12 Jan by the person who booked. Reason: …".
- **Participants** show name and email. A participant whose address is an account shows that person's name and "In your organization". "Answers" opens what the person wrote when booking. Above 50, the last line is "and 12 more".
- **Rows.** List, board and table rows get one chip after Plane's date chips, "10:00 to 10:30", and "Join" when there is a link; both are Plane's property chips. The calendar block shows the start time before the title. Plane's state chip already says Cancelled. The type is not drawn as an icon of its own in this version: the chip is what tells a Meeting from a task.
- **States.** Loading: the section shows two skeleton rows. Error: "Could not load the meeting. Retry." in the section; Plane's part of the item still works. Saving fails after the item was created: the toast of the table below, with "Open". No access: the section is absent, like the item.
- **Phone.** The block is one column. The time chip is the first chip to stay when a row is narrow.
- **Chosen:** a section of the Properties panel. **Rejected:** a tab or a page "Meetings", because the calendar layout with a filter is that page already (rule 3 of section 1).

**Every text, in both languages.** Namespace `od-meetings` on the web; the server's failures and notices are in `locale/{en,ar}/meetings.json`. Calendly, Zoom and the scope names stay in Latin letters and are isolated. The Arabic follows `voice.md`: verbal nouns on buttons, no verb that agrees with a person, and no word for "successfully". A person who booked is «صاحب الحجز», a host is «المضيف», a participant is «مشارك», and an event type is «نوع الحدث»; these four are new terms for `research/arabic-terms.md` and wait for the native reviewer like the rest (FR-07.6).

| Where                           | English                                                                                                                                                                                                                                                                                              | Arabic                                                                                                                                                                                                                             |
| ------------------------------- | ---------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- | ---------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| Page name, type name            | Meetings · Meeting                                                                                                                                                                                                                                                                                   | الاجتماعات · اجتماع                                                                                                                                                                                                                |
| Page, first line                | Meetings booked in Calendly can become work items of the type Meeting in your projects.                                                                                                                                                                                                              | الاجتماعات المحجوزة عبر Calendly يمكن أن تصبح عناصر عمل من نوع «اجتماع» في مشاريعكم.                                                                                                                                               |
| Not connected                   | Calendly is not connected.                                                                                                                                                                                                                                                                           | Calendly غير مرتبط.                                                                                                                                                                                                                |
| Token field                     | Personal access token                                                                                                                                                                                                                                                                                | رمز الوصول الشخصي                                                                                                                                                                                                                  |
| Token help                      | Create it in Calendly as an owner or admin of your Calendly organization, with the scopes users:read, event_types:read and scheduled_events:read.                                                                                                                                                    | يُنشأ في Calendly بحساب مالك مؤسستكم هناك أو أحد مسؤوليها، بالنطاقات users:read و event_types:read و scheduled_events:read.                                                                                                        |
| Before connecting               | With this token {product} reads the upcoming meetings of your whole Calendly organization every 15 minutes. It keeps only meetings of event types that you link to a project below.                                                                                                                  | بهذا الرمز يقرأ {product} كل 15 دقيقة الاجتماعات القادمة لمؤسستكم كلها في Calendly، ولا يحتفظ إلا باجتماعات أنواع الأحداث التي تُربط بمشروع في الأسفل.                                                                             |
| Buttons                         | Connect · Replace token · Test the connection · Disconnect · Read now · Read the list again                                                                                                                                                                                                          | ربط · استبدال الرمز · اختبار الاتصال · قطع الاتصال · قراءة الآن · قراءة القائمة من جديد                                                                                                                                            |
| While checking                  | Checking the token with Calendly.                                                                                                                                                                                                                                                                    | جارٍ التحقق من الرمز لدى Calendly.                                                                                                                                                                                                 |
| Connected                       | Connected as {name} since {date}.                                                                                                                                                                                                                                                                    | مرتبط بحساب {name} منذ {date}.                                                                                                                                                                                                     |
| Saved token                     | A token is saved. Enter a new one to replace it.                                                                                                                                                                                                                                                     | يوجد رمز محفوظ، ولاستبداله يُكتب رمز جديد.                                                                                                                                                                                         |
| Test passed                     | It works. Calendly answered as {name}, and the token can read the event types and meetings of the whole organization.                                                                                                                                                                                | الاتصال يعمل. أجاب Calendly بحساب {name}، والرمز يتيح قراءة أنواع الأحداث واجتماعات المؤسسة كلها.                                                                                                                                  |
| Token refused                   | Calendly refused the token. Check that it was copied whole and has not been revoked.                                                                                                                                                                                                                 | رفض Calendly الرمز. يلزم التأكد من نسخه كاملًا ومن أنه لم يُلغَ.                                                                                                                                                                   |
| Scope missing                   | The token lacks a scope: {scopes}. Create a new token that has it.                                                                                                                                                                                                                                   | ينقص الرمز نطاق: {scopes}. يلزم إنشاء رمز جديد يتضمنه.                                                                                                                                                                             |
| Not an admin's token            | This token cannot read the whole organization. Use the token of an owner or admin of your Calendly organization.                                                                                                                                                                                     | هذا الرمز لا يتيح قراءة المؤسسة كلها. يلزم رمز مالك مؤسستكم في Calendly أو أحد مسؤوليها.                                                                                                                                           |
| Not reachable                   | Calendly could not be reached from this server. Check that the server may open api.calendly.com.                                                                                                                                                                                                     | تعذر الوصول إلى Calendly من هذا الخادم. يلزم التأكد من أن الخادم مسموح له بفتح api.calendly.com.                                                                                                                                   |
| No usable answer                | Calendly did not give a usable answer. Try again in a few minutes.                                                                                                                                                                                                                                   | لم يُعطِ Calendly إجابة صالحة. يمكنك المحاولة بعد دقائق.                                                                                                                                                                           |
| Another organization            | This token belongs to another Calendly organization. Disconnect first, then connect the new one.                                                                                                                                                                                                     | هذا الرمز يخص مؤسسة أخرى في Calendly. يلزم قطع الاتصال أولًا ثم ربط المؤسسة الجديدة.                                                                                                                                               |
| Status, good                    | Calendly was last read at {time}. Meetings that follow Calendly: {count}.                                                                                                                                                                                                                            | آخر قراءة من Calendly في {time}. عدد الاجتماعات التي تتبع Calendly: {count}.                                                                                                                                                       |
| Status, failing                 | Calendly has not answered since {time}. The next try is at {next}. Meetings already here stay as they are.                                                                                                                                                                                           | لم يُجب Calendly منذ {time}. المحاولة التالية في {next}. الاجتماعات الموجودة هنا تبقى كما هي.                                                                                                                                      |
| Status, refused                 | Calendly refused the token on {time}. Reading has stopped. Enter a new token.                                                                                                                                                                                                                        | رفض Calendly الرمز في {time} فتوقفت القراءة. يلزم إدخال رمز جديد.                                                                                                                                                                  |
| Status, unreadable              | The saved token can no longer be read. Enter it again.                                                                                                                                                                                                                                               | تعذرت قراءة الرمز المحفوظ. يلزم إدخاله من جديد.                                                                                                                                                                                    |
| Read now, toast                 | Calendly is being read now.                                                                                                                                                                                                                                                                          | تجري قراءة Calendly الآن.                                                                                                                                                                                                          |
| Read now, too soon              | Calendly was read less than a minute ago.                                                                                                                                                                                                                                                            | قُرئ Calendly قبل أقل من دقيقة.                                                                                                                                                                                                    |
| Disconnect dialog               | Disconnect Calendly? The token and all links to projects are deleted. Meetings already created stay in their projects. They no longer follow changes made in Calendly, and their time and place can then be changed here.                                                                            | قطع الاتصال بـ Calendly؟ يُحذف الرمز وجميع الروابط بالمشاريع. الاجتماعات التي أُنشئت تبقى في مشاريعها، ولا تتبع بعد ذلك ما يتغير في Calendly، ويمكن عندئذ تعديل وقتها ومكانها هنا.                                                 |
| Disconnected, toast             | Calendly is disconnected.                                                                                                                                                                                                                                                                            | تم قطع الاتصال بـ Calendly.                                                                                                                                                                                                        |
| Links, heading                  | Where booked meetings go                                                                                                                                                                                                                                                                             | أين تذهب الاجتماعات المحجوزة                                                                                                                                                                                                       |
| Links, about                    | A booking of a linked event type becomes a Meeting in that project. Bookings of all other event types are ignored, and nothing about them is kept.                                                                                                                                                   | حجز من نوع حدث مربوط يصبح اجتماعًا في ذلك المشروع. الحجوزات من سائر الأنواع تُتجاهل ولا يُحفظ عنها شيء.                                                                                                                            |
| Columns                         | Event type in Calendly · Owner · Project                                                                                                                                                                                                                                                             | نوع الحدث في Calendly · صاحبه · المشروع                                                                                                                                                                                            |
| Select, empty                   | Not linked                                                                                                                                                                                                                                                                                           | غير مربوط                                                                                                                                                                                                                          |
| Row marks                       | Switched off in Calendly · No longer in Calendly · This project is archived. New meetings are not created.                                                                                                                                                                                           | موقوف في Calendly · لم يعد موجودًا في Calendly · هذا المشروع مؤرشف، فلا تُنشأ اجتماعات جديدة.                                                                                                                                      |
| Link dialog                     | Link "{type}" to {project}? Upcoming meetings of this type, up to 60 days ahead, appear in {project} within 15 minutes, and every new booking after that. Everyone who can open {project} will see the names, email addresses and answers of the people who booked. The project's managers are told. | ربط «{type}» بمشروع {project}؟ الاجتماعات القادمة من هذا النوع، حتى 60 يومًا، تظهر في {project} خلال 15 دقيقة، ثم كل حجز جديد. كل من يستطيع فتح {project} سيرى أسماء أصحاب الحجز وعناوين بريدهم وإجاباتهم. ويُبلَّغ مديرو المشروع. |
| Link dialog, moving             | Meetings already in {old} stay there.                                                                                                                                                                                                                                                                | الاجتماعات الموجودة في {old} تبقى فيه.                                                                                                                                                                                             |
| Unlink dialog                   | Remove the link of "{type}"? New bookings of this type are ignored from now on. Meetings already in {project} stay there and no longer follow Calendly. The project's managers are told.                                                                                                             | إزالة ربط «{type}»؟ تُتجاهل الحجوزات الجديدة من هذا النوع من الآن. الاجتماعات الموجودة في {project} تبقى فيه ولا تتبع Calendly بعد ذلك. ويُبلَّغ مديرو المشروع.                                                                    |
| Dialog buttons                  | Link · Remove link · Cancel                                                                                                                                                                                                                                                                          | ربط · إزالة الربط · إلغاء                                                                                                                                                                                                          |
| No event types                  | Calendly has no event types yet. Create one in Calendly, then read the list again.                                                                                                                                                                                                                   | لا توجد أنواع أحداث في Calendly حتى الآن. بعد إنشاء نوع هناك تُقرأ القائمة من جديد.                                                                                                                                                |
| List not read                   | The list could not be read from Calendly. The links below are the saved ones.                                                                                                                                                                                                                        | تعذرت قراءة القائمة من Calendly. الروابط أدناه هي المحفوظة.                                                                                                                                                                        |
| Foot line                       | Changes on this page go to the audit log. Names and addresses of people who book never do.                                                                                                                                                                                                           | التغييرات في هذه الصفحة تُسجَّل في سجل التدقيق، أما أسماء أصحاب الحجز وعناوينهم فلا تُسجَّل أبدًا.                                                                                                                                 |
| Permission, on Roles and access | Connect Calendly and choose the projects that booked meetings go to                                                                                                                                                                                                                                  | ربط Calendly واختيار المشاريع التي تذهب إليها الاجتماعات المحجوزة                                                                                                                                                                  |
| Notice: refused                 | Calendly refused the token. Booked meetings no longer arrive. Enter a new token on the Meetings settings page.                                                                                                                                                                                       | رفض Calendly الرمز. لم تعد الاجتماعات المحجوزة تصل، ويلزم إدخال رمز جديد في صفحة إعدادات الاجتماعات.                                                                                                                               |
| Notice: failing                 | Calendly has not answered for an hour. Meetings are not updated until it answers again. The Meetings settings page shows the reason.                                                                                                                                                                 | Calendly لا يُجيب منذ ساعة. لا تُحدَّث الاجتماعات إلى أن يُجيب من جديد، والسبب معروض في صفحة إعدادات الاجتماعات.                                                                                                                   |
| Notice: linked                  | Calendly meetings now arrive in {project}. {admin} linked the event type "{type}". Each booking becomes a Meeting in this project, with the names and email addresses of the people who booked.                                                                                                      | اجتماعات Calendly تصل الآن إلى {project}. ربط من {admin} لنوع الحدث «{type}». كل حجز منه يصبح اجتماعًا في هذا المشروع، مع أسماء أصحاب الحجز وعناوين بريدهم.                                                                        |
| Notice: unlinked                | Calendly meetings no longer arrive in {project}. {admin} removed the link of the event type "{type}". Meetings already here stay and can be changed here.                                                                                                                                            | اجتماعات Calendly لم تعد تصل إلى {project}. إزالة من {admin} لربط نوع الحدث «{type}». الاجتماعات الموجودة تبقى ويمكن تعديلها هنا.                                                                                                  |
| Window: switch, title           | Work item · Meeting · New meeting                                                                                                                                                                                                                                                                    | عنصر عمل · اجتماع · اجتماع جديد                                                                                                                                                                                                    |
| Section heading                 | Meeting                                                                                                                                                                                                                                                                                              | الاجتماع                                                                                                                                                                                                                           |
| Rows                            | Starts · Ends · Place · Join link · Hosts in Calendly · Participants                                                                                                                                                                                                                                 | يبدأ · ينتهي · المكان · رابط الانضمام · المضيفون في Calendly · المشاركون                                                                                                                                                           |
| Time zone line                  | Times are shown in your time zone, {zone}.                                                                                                                                                                                                                                                           | الأوقات معروضة بمنطقتك الزمنية، {zone}.                                                                                                                                                                                            |
| Row chip                        | {start} to {end}                                                                                                                                                                                                                                                                                     | من {start} إلى {end}                                                                                                                                                                                                               |
| Join                            | Join                                                                                                                                                                                                                                                                                                 | انضمام                                                                                                                                                                                                                             |
| Link not ready                  | The link is not ready yet. Calendly is still creating it.                                                                                                                                                                                                                                            | الرابط غير جاهز بعد، وما زال Calendly ينشئه.                                                                                                                                                                                       |
| Link failed                     | Calendly could not create the link. The details are in Calendly.                                                                                                                                                                                                                                     | تعذر على Calendly إنشاء الرابط، والتفاصيل في Calendly.                                                                                                                                                                             |
| Phone                           | Phone call. The number is in Calendly.                                                                                                                                                                                                                                                               | مكالمة هاتفية. الرقم في Calendly.                                                                                                                                                                                                  |
| Follows Calendly                | Booked in Calendly. Time, place and participants are changed there.                                                                                                                                                                                                                                  | حُجز عبر Calendly، ويُعدَّل الوقت والمكان والمشاركون هناك.                                                                                                                                                                         |
| Moved                           | Moved in Calendly on {date}. It was {old}.                                                                                                                                                                                                                                                           | نُقل في Calendly بتاريخ {date}، وكان موعده {old}.                                                                                                                                                                                  |
| Cancelled                       | Cancelled in Calendly on {date} by the host. · Cancelled in Calendly on {date} by the person who booked. · Reason: {reason}                                                                                                                                                                          | أُلغي في Calendly بتاريخ {date} من المضيف. · أُلغي في Calendly بتاريخ {date} من صاحب الحجز. · السبب: {reason}                                                                                                                      |
| Participants                    | Add a participant · Name · Email (optional) · Remove · Answers · In your organization                                                                                                                                                                                                                | إضافة مشارك · الاسم · البريد الإلكتروني (اختياري) · إزالة · الإجابات · من داخل المؤسسة                                                                                                                                             |
| More participants               | and {count} more                                                                                                                                                                                                                                                                                     | و{count} آخرون (with the plural forms of the string file)                                                                                                                                                                          |
| No participants                 | Nobody else is listed.                                                                                                                                                                                                                                                                               | لا مشاركين آخرين.                                                                                                                                                                                                                  |
| Outside people                  | Participants from outside get no account and no message from {product}.                                                                                                                                                                                                                              | المشاركون من خارج المؤسسة لا يُنشأ لهم حساب ولا تصلهم رسائل من {product}.                                                                                                                                                          |
| Answers removed                 | Answers are removed 30 days after the meeting.                                                                                                                                                                                                                                                       | تُحذف الإجابات بعد 30 يومًا من الاجتماع.                                                                                                                                                                                           |
| Participants removed            | Names and answers were removed 30 days after the meeting was cancelled.                                                                                                                                                                                                                              | حُذفت الأسماء والإجابات بعد 30 يومًا من إلغاء الاجتماع.                                                                                                                                                                            |
| Dates follow                    | Start date and due date follow the meeting.                                                                                                                                                                                                                                                          | تاريخ البدء وتاريخ الاستحقاق يتبعان موعد الاجتماع.                                                                                                                                                                                 |
| End before start                | The end is before the start. Choose a later end.                                                                                                                                                                                                                                                     | وقت الانتهاء يسبق وقت البدء. يلزم اختيار وقت انتهاء لاحق.                                                                                                                                                                          |
| Too long                        | A meeting can last 7 days at most.                                                                                                                                                                                                                                                                   | أقصى مدة للاجتماع 7 أيام.                                                                                                                                                                                                          |
| Too many                        | A meeting holds 50 participants at most.                                                                                                                                                                                                                                                             | أقصى عدد للمشاركين في الاجتماع 50.                                                                                                                                                                                                 |
| Set in Calendly, refused        | This meeting was booked in Calendly. Change its time, place and participants there.                                                                                                                                                                                                                  | حُجز هذا الاجتماع عبر Calendly، ويُعدَّل وقته ومكانه والمشاركون فيه هناك.                                                                                                                                                          |
| Not saved, toast                | The work item was created. Its meeting time was not saved. · Open                                                                                                                                                                                                                                    | أُنشئ عنصر العمل، ولم يُحفظ وقت الاجتماع. · فتح                                                                                                                                                                                    |
| Load failed                     | Could not load the meeting. Retry.                                                                                                                                                                                                                                                                   | تعذر تحميل الاجتماع. إعادة المحاولة.                                                                                                                                                                                               |

### 8.25 Templates (FR-24) · mockup `mockups/templates.html`

Added on 2026-12-17 for SRS 2.1. Architecture and data are in `design.md` section 11.14. This section replaces the row "Templates and recurring tasks" of 8.23 and moves new page 3 of section 6.1 from project settings to the sidebar.

**Lives in:** one new page, "Templates", in the sidebar's section "More" (`apps/web/orgdesk/templates/`; the Workspace section is gone since TK-401), with the editor of one template and the table for many as its sub-pages; Plane's New work item, New cycle and New project windows; the menus of a work item, a cycle and a project; the Properties panel; the project's Automations page; the General page of the workspace settings.

**Why a page, and why there.** Plane has no page that lists things of three kinds across projects, and a template is not owned by one project: the same "Onboarding" is used in three. A page in project settings, as version 2.0 had it, would hide templates from the people who use them and would need a second list for templates that are shared wider. The page uses Plane's list page parts: the page header with search, filter and display menus, `ListLayout` and `ListItem` (`C/core/list`), `EmptyStateDetailed`, and the peek view's frame for looking inside. The entry shows for everyone who may create a work item or a project anywhere.

```
Templates                                   [ Search ] [ Kind v ] [ From v ] [ Display v ]   [ New template v ]
Work items  · 4
  (user+)  Onboarding a new employee      12 work items · 7 variables   Everyone        Used 14 times, last on 12 Dec   [Use] [...]
  (calc)   Monthly closing                 9 work items · 3 variables   Finance         Repeats monthly                 [Use] [...]
  (bug)    Bug report                      1 work item  · 2 variables   Website renewal Not used yet                    [Use] [...]
Cycles  · 1
  (cycle)  Two-week release               10 work items · 3 variables   Private         Draft. Not published yet.       [Use] [...]
Projects  · 2
  (case)   Client project                 24 work items · 5 variables   Example         Used 3 times                    [Use] [...]
```

- **A row** is Plane's list row: icon, name in the reader's language, what is inside in numbers, who it is shared with, and its last use. "Use" is the one button; the menu holds Create many, Open, Duplicate, Share, Repeat, Delete. Selecting the row itself opens the template in a peek view: its outline, its variables and its dates as sentences, with "Use" and "Create many" in the header. So a person sees what is inside before choosing (FR-24.7).
- **Group, filter, sort.** Display offers grouping by kind (the start value), by who it is shared with, or by owner, and sorting by last use, name or number of uses. The filter "From" has Yours, Shared with you, Examples, Repeating. The choices are kept per person, as Plane keeps display settings.
- **Chosen:** a list. **Rejected:** cards with a picture of each template. A card shows less text in more room, and the text is what tells two templates apart.
- **Empty:** "No templates yet. A template is a plan you use again and again: fill in what differs, and the work items are created with their people and dates." with "New template" and "Look at the examples". **No match:** "No template is called 'xyz'." **Loading:** skeleton rows. **Error:** "Could not load the templates. Retry." **No access:** the entry is absent.
- **Working days not confirmed:** one line above the list for org admins, "Working days are Sunday to Thursday. Confirm or change them.", which opens the settings section below.

**The editor** (`/templates/:id`).

```
< Templates   Onboarding a new employee  [EN|AR]   Work item      Draft. Your changes are not published yet.   [Share] [Use] [Publish]
+-- Work items ----------------------------------------------------------+-- Variables | Preview ---------------+
| 1  Onboard [Employee]                 (o) Todo   =  [Manager]          | Employee        Text       required  |
|      start: 1 week before [First day]      due: 1 month after [First day]| First day       Date       required  |
|   2  Order a laptop for [Employee]    (o) Todo   ^  [IT contact]       | Manager         Person     required  |
|        due: 5 working days before [First day]    only when Needs a laptop| IT contact      Person               |
|   3  Create the accounts              (o) Todo   =  [IT contact]       | Buddy           Person               |
|        due: 2 working days before [First day]                          | Needs a laptop  Yes or no  yes       |
|   4  Walk [Employee] through the first week      [Buddy]               | Works from      Choice     Office    |
|        start: on [First day]     due: 1 week after [First day]         |                                      |
|   + Add a work item                                                    | [ + Add a variable ]                 |
+------------------------------------------------------------------------+--------------------------------------+
```

- **The outline is Plane's list layout.** Rows are Plane's list rows with the same chips for state, priority, assignee, labels, dates and estimate, and sub-items are indented under their parent as in Plane's sub-work-item list. A row has a number, which date rules and dependencies use. Quick-add at the end of each level is Plane's quick-add row. Selecting a row opens it at the side, in the frame of the peek view: title, description in Plane's editor, the property rows of Plane's Properties panel, the custom fields of its type (TK-205), "Only when", and its dependencies.
- **A variable is a chip** wherever it stands: in a title, in a description, in an assignee chip, in a date chip. The chip carries the variable's name in the reader's language and an icon for its type; it is never told by colour alone. In a title or a description it is put in by typing `{{`, by the button "Variable" beside the field, or from Plane's slash menu in a description. All three open the same list, which ends with "New variable". An Arabic keyboard needs two key presses for each brace, so the button is always there.
- **The Variables tab** lists them in the order the person will fill them in. A variable opens in place: name in both languages with the `NameFields` control of our forms, help text, type, default, required, and for a choice its options. "Translate" fills in the missing language of all names at once where AI is on (FR-07.9). Deleting a variable that is used is refused with the list of places, each of which jumps to its row.
- **A date** opens the date rule control:

```
Due date of 2 "Order a laptop for [Employee]"
( No date | A fixed date | Worked out )
[ 5 ] [ working days v ] [ before v ] [ First day v ]
If that is a day off:  ( Keep it | Next working day | Working day before )
Rule   ONWORKDAY({{first_day}} - 5 working days, "previous")             [Write it by hand]
For the example values: Sun 24 Jan 2027
```

The four controls in the middle are the plain-words way; the line "Rule" shows the same thing typed and can be changed by hand. A rule the picker cannot show stays as typed, with its sentence or its text above the result. The anchor list holds: the day of creating, the start date, every date variable, and the start and due date of every other work item and cycle, each by number and title. The check runs 300 ms after typing stops, as in the formula editor (8.17), and a problem names what to change.

- **The Preview tab** fills the template with example values, which the person can change there, and shows what would be created: the same outline with real titles, names and dates, and under "Timeline" the bars of Plane's timeline layout. Changing the example "First day" moves every bar. What would be left out is listed under the outline. "Nothing is saved by a preview." stands at its foot.
- **Draft and Publish.** Changes are saved as a draft while the person works; the header says so. "Publish" checks everything and either lists what must be corrected, each line jumping to its place, or asks: "Publish version 4? From now on, everyone who uses this template gets this version. What was already created does not change." The Versions menu lists earlier versions with "Read" and "Take back as draft".
- **Chosen:** an editor that is the list of work items. **Rejected:** a form with one section per task: it hides the order and the sub-items, which are the template. **Rejected:** editing a real hidden project as the template: it would need a project, with members and numbers, for something that is none.
- **A Cycle template** has one row above the outline for the cycle: name, description, start and end. **A Project template** has tabs above the outline: Work items, Cycles, Modules, States, Labels, Views, Settings. Each tab is the list Plane shows on the matching page of project settings, with the same controls.
- **Empty:** "This template has no work items yet. Add the first one, or save an existing work item as a template." **Loading:** the skeleton of Plane's list. **Error on saving the draft:** a line in the header, "Not saved. Your last changes are still on this page.", with "Try again"; nothing is lost. **Somebody else changed the draft:** "Mona Aziz changed this draft a minute ago. Load her version, or keep yours." **No right to change:** the outline is read-only, with "Duplicate" in the header.

**Using a template once.**

```
+-- New from template: Onboarding a new employee ----------------------------------+
| [ People operations v ]  [ From template: Onboarding a new employee  x ]          |
| Fill in                                 | What will be created                   |
|  Employee *       [ Lina Mansour      ] |  1  Onboard Lina Mansour               |
|  First day *      [ 31 Jan 2027       ] |       24 Jan to 28 Feb · Sara Haddad   |
|  Manager *        [ Sara Haddad     v ] |    2  Order a laptop for Lina Mansour  |
|  IT contact       [ Omar Khalil     v ] |        due Sun 24 Jan · Omar Khalil    |
|  Buddy            [                 v ] |    3  Create the accounts              |
|  Needs a laptop   (x) Yes  ( ) No       |    4  Walk Lina Mansour through …      |
|  Works from       [ Office          v ] |        nobody assigned: Buddy is empty |
|                                         |  12 work items · List | Timeline       |
| Left out: the label "People" does not exist in People operations.                |
|                 [ Create many ]              [ Discard ]  [ Create 12 work items ]|
+----------------------------------------------------------------------------------+
```

- **In Plane's New work item window** a chip "From template" stands beside the project chip. It opens a list in the groups This project, the project's department, the organization, Shared with you, Yours and Examples, with search, and with the inside of the focused template beside the list. With a template chosen, the window's body is the two columns above, in the place where a request type puts its form (8.2). Removing the chip brings Plane's form back as it was.
- **The inputs are Plane's own:** its text input, its date picker, and its member dropdown for a person, which offers only people who can be assigned in the chosen project. A number and an amount of money use the inputs of the custom fields (TK-203); until those exist, one small amount input of ours stands in.
- **The right column is the real plan** from the server, asked for 300 ms after a value changes. A problem shows under its field and in the plan at the work item it concerns. The button counts what it will create and is disabled, with the reason beside it, while a required value is missing.
- **New cycle and New project windows** get the same chip. In the New project window Plane's own fields stay above: name, code, description, cover and lead; the template's variables and "Start date" follow, and the plan says in numbers what will be created and who will be added as a member.
- **States.** Creating: the button reads "Creating…" and is disabled. Created inside the call: the window closes and a toast says "Created WEB-214 and 11 sub-items." with "Open". A larger one: the window shows "Creating. 40 of 156 done. You can close this window; you are told when it has finished." Failed: the window stays with every value, and a line above the footer says what happened and what to do.
- **Chosen:** the plan beside the form. **Rejected:** a wizard of three steps. The plan is what tells the person that a value is wrong, so it must be visible while they type.

**Many at once** (`/templates/:id/many`).

```
< Onboarding a new employee   Create many                                    Version 3 · People operations v
Paste rows from a spreadsheet, or type. One row creates one work item with its sub-items.
     Employee *      First day *    Manager *        IT contact     Laptop   Works from   Creates
 1   Lina Mansour    31 Jan 2027    Sara Haddad      Omar Khalil    Yes      Office       12 · 24 Jan to 1 Mar
 2   Yusuf Darwish   31 Jan 2027    Sara Haddad      Omar Khalil    No       Remote       11 · 24 Jan to 1 Mar
 3   Reem Nasser     14 Feb 2027    sam              Omar Khalil    Yes      Hybrid       —
                                    (!) Nobody is called "sam".              (!) "Hybrid" is not one of: Office, Remote.
 +  Add a row
3 rows, 23 work items so far. 2 cells need correcting.                [ Preview of row 1 ]     [ Create 3 ]
```

- **A table for editing, in Plane's look.** It has the header, row height and cell borders of Plane's spreadsheet layout (`C/issues/issue-layouts/spreadsheet/`). Its cells are plain inputs, so that typing and pasting are fast; a person or choice cell completes what is typed. The columns are "Start date", when the template uses it, and the variables in their order. For a Project template the first columns are Name, Code and Lead.
- **Paste** takes cells from a spreadsheet as they are copied, starting at the focused cell, and adds rows as needed. **Fill down** copies the focused cell to the rows below it that are selected, or to all below; it is in the cell's menu, on the cell's corner handle, and on Ctrl+D. Rows are removed from the row menu.
- **A problem is at its cell:** the cell gets the danger border and an alert icon, and the words stand under the row, tied to the cell for screen readers. The footer counts the cells that need correcting, and "Create" is disabled until there are none. The column "Creates" shows, per row, how many work items and the first and last date.
- **"Preview of row"** opens the plan of the focused row at the side, as in the window above.
- **After "Create":** each row shows Waiting, Creating, Created with a link, or Not created with the reason. A polite live region says "5 of 12 created." at most every five seconds. When all are done: "12 created." with "Take back" for 24 hours. Rows that failed stay editable, with "Create the 2 again".
- **Taking back asks first:** "Take back what this run created? 156 work items in People operations are deleted. Anything that somebody has changed since stays, with everything of its row. People who were told keep their notice. You can do this until 18 Dec, 10:42." Focus is on Cancel. The result names each row that stays and why.
- **Chosen:** a table on a page of its own. **Rejected:** uploading a CSV file: it adds a file between the person and the table, and the import wizard (FR-28) already serves files. **Rejected:** the table inside the window: twelve columns do not fit a dialog.
- **Empty:** three empty rows and the first line of the picture. **Loading:** skeleton rows. **A newer version exists:** "Version 4 was published while this table was open. This run uses version 3. Use version 4."

**Saving as a template.** "Save as template" is in the menu of a work item, a cycle and a project. It opens one dialog:

```
Save "Website launch" as a template
Name *  [ Website launch            ] (EN | AR)
Copied      14 work items with their titles, descriptions, states, priorities, labels and estimates.
            Dates, as distances from the start.
Not copied  People (5), comments (31), files (8), history, and the values of 2 restricted fields.
[x] Turn the 5 people into variables
The template is private until you share it.                              [ Cancel ]  [ Save template ]
```

The two lists come from the server before anything is saved. Consequences stand before the action (`voice.md`). After saving, a toast offers "Open the template".

**Sharing** is a dialog with the AudiencePicker (8.11) and, under it, a place picker "Offer it in" («إتاحته في»): the tree of 8.26 with the organization, departments, folders, projects and lists where the person may share. A template shared with a place is offered in every project and list inside it, so the templates of the organization, of the department and of the project add up (FR-37.8). The picker in the three "New" windows names where each template comes from: This project, {department}, {organization}, Shared with you, Yours, Examples. Its first line is "Sharing lets people read and use the template. It gives no access to any project or work item." For a template saved from a project it adds "This template was saved from Acme rollout. Its managers are told when you share it with people who cannot open that project." A person set by name in the template is listed once more: "Everyone who can use this template will see the name Sara Haddad."

**On the work that was made.** One line at the foot of the Properties panel of a work item, of a cycle's side panel and of the project's General page: "Made from the template Onboarding a new employee, version 3, by Sara Haddad on 17 Dec." The name is a link for who may see the template; for others the line reads "Made from a template by Sara Haddad on 17 Dec."

**Repeating.** The Properties panel of a work item gets a row "Repeats", after Plane's date rows, built like them. It opens a dialog: how often (the control of personal tasks, 8.3), or "a number of days after the last one is finished"; how many days before its start each one is created; for a template with variables, a value or a rule for each; and the line "Created as Sara Haddad, with what Sara Haddad may do." The same dialog opens from "Repeat" in a template's menu. Schedules are listed under the filter "Repeating" of the Templates page and, for one project, in a section "Repeating work" on Plane's Automations page, with the next day, the last result and a pause switch. A paused schedule says why in words.

**Working days** is a section on the General page of the workspace settings, under time zone: seven day toggles, "The week starts on", and a list of holidays with a date and a name in both languages. Its help line is "Templates and time targets count working days with this."

**Phone.** The Templates page is Plane's wrapped list rows. "Use" works: the window is full screen, the form first and the plan under it as a collapsed row "What will be created, 12 work items". The editor and the table for many need 768 px; below that the editor shows the outline read-only with "Open this on a wider screen to change the template. You can read and use it here.", and "Create many" is not offered. Controls are 44 px high and inputs use 16 px text (section 11).

**Arabic.** The page, the outline, the form and the table mirror: the first column is on the right. A chip shows the variable's Arabic name. Typed rules, variable keys and pasted email addresses are left-to-right islands (rule 7 of 2.7), and the timeline in the preview keeps time running left to right (rule 10). Cells accept Arabic-Indic digits and month names; dates are shown with Western digits (rule 6). Titles a person typed are `dir="auto"`.

**Dark theme.** Everything is drawn from tokens. A variable chip is the accent-subtle background with accent text, which section 2.2 guarantees at 4.5 to 1 in both themes. A date that is worked out is Plane's date chip with a small "calculated" icon before it. Problems use the danger text and border with an icon.

**Keyboard.** The outline is a tree: Up and Down move, Right and Left open and close a level, Enter opens the work item at the side, Alt+Up and Alt+Down move a row, Alt+Right and Alt+Left make it a sub-item or lift it out; the same four are in the row menu (2.5.7). In a title, `{{` opens the variable list at the cursor, arrows move, Enter inserts, Escape closes and leaves the two characters. A chip is one character for the arrow keys and Backspace. The table is a grid: arrows move between cells, Enter or typing starts editing, Escape gives the old value back, Tab moves to the next cell, Ctrl+D fills down, Ctrl+V pastes. There is no single-key shortcut that creates. Dialogs trap focus and return it (12.2).

**Screen reader.** The outline has `role="tree"` with levels; a row is read as "2, Order a laptop for, variable Employee, due 5 working days before First day, only when Needs a laptop". A chip's name starts with the word "variable". The date rule control reads its sentence and its result after every change. The table has `role="grid"` with column and row headers; a cell with a problem has `aria-invalid` and is described by the problem's text. Progress is a polite live region. The preview's timeline has a table form, the List tab, so nothing is told by the bars alone (2.4).

**New components** (`apps/web/orgdesk/templates/`), added to the list of 6.2:

| Component                              | Why Plane has nothing for it                                                                                                                           | Used in                                                   |
| -------------------------------------- | ------------------------------------------------------------------------------------------------------------------------------------------------------ | --------------------------------------------------------- |
| **VariableText** with **VariableChip** | Plane's title input is a plain input, and its editor has no chip for a blank                                                                           | Titles in the editor; a TipTap extension for descriptions |
| **DateRuleControl**                    | Plane's date picker chooses a day, never a rule                                                                                                        | The editor; a schedule's values                           |
| **TemplatePlan**                       | The plan is not yet a work item, so Plane's stores do not hold it. Its rows are Plane's list row markup, and its timeline is Plane's chart             | The Preview tab, the windows, the table                   |
| **ManyTable**                          | Plane's spreadsheet layout edits one stored work item per row through dropdowns; this table edits rows that do not exist yet and must take pasted text | The table for many                                        |

Extended, not new: the outline (Plane's list layout and sub-work-item rows), the item side panel (the peek view's frame with Plane's property rows), the lists of states, labels, modules, cycles and views in a Project template (the lists of Plane's settings pages), the picker (Plane's searchable dropdown with a side pane), the sharing dialog (AudiencePicker and Plane's project dropdown), the repeat control (the one of personal tasks).

**Every text, in both languages.** Namespace `od-templates` on the web; the server's problems and notices are in `locale/{en,ar}/templates.json`. Plane's own catalogue file of the same subject is neither used nor read. The Arabic follows `voice.md`: verbal nouns on buttons, no verb that agrees with a person, no word for "successfully". New terms for `research/arabic-terms.md`: a variable is «متغيّر», a date rule «قاعدة التاريخ», a version «إصدار», working days «أيام العمل», taking back «تراجع». They wait for the native reviewer like the rest (FR-07.6). Counted nouns take their forms from the plural rules of the string files.

| Where                        | English                                                                                                                                                                                                                         | Arabic                                                                                                                                                     |
| ---------------------------- | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- | ---------------------------------------------------------------------------------------------------------------------------------------------------------- |
| Page name, sidebar           | Templates                                                                                                                                                                                                                       | القوالب                                                                                                                                                    |
| Kinds                        | Work item · Cycle · Project                                                                                                                                                                                                     | عنصر عمل · دورة · مشروع                                                                                                                                    |
| Buttons                      | New template · Use · Create many · Duplicate · Share · Publish · Preview · Repeat                                                                                                                                               | قالب جديد · استخدام · إنشاء عدة · إنشاء نسخة · مشاركة · نشر · معاينة · تكرار                                                                               |
| In Plane's windows and menus | From template · Save as template                                                                                                                                                                                                | من قالب · حفظ كقالب                                                                                                                                        |
| Filter "From"                | Yours · Shared with you · Examples · Repeating                                                                                                                                                                                  | قوالبك · مشاركة معك · أمثلة · متكررة                                                                                                                       |
| Group by                     | Kind · Shared with · Owner                                                                                                                                                                                                      | النوع · المشاركة · المالك                                                                                                                                  |
| Row, inside                  | {items} work items · {variables} variables                                                                                                                                                                                      | {items} عناصر عمل · {variables} متغيرات                                                                                                                    |
| Row, use                     | Used {count} times, last on {date} · Not used yet                                                                                                                                                                               | استُخدم {count} مرات، آخرها في {date} · لم يُستخدم بعد                                                                                                     |
| Sharing chip                 | Private · Everyone · Example · Shared with {count} people                                                                                                                                                                       | خاص · الجميع · مثال · مشارك مع {count} أشخاص                                                                                                               |
| Empty page                   | No templates yet. A template is a plan you use again and again: fill in what differs, and the work items are created with their people and dates.                                                                               | لا قوالب بعد. القالب خطة تُستخدم مرة بعد مرة: تُملأ الفروق، فتُنشأ عناصر العمل بأصحابها وتواريخها.                                                         |
| No match                     | No template is called "{q}".                                                                                                                                                                                                    | لا قالب باسم «{q}».                                                                                                                                        |
| Working days line            | Working days are Sunday to Thursday. Confirm or change them.                                                                                                                                                                    | أيام العمل من الأحد إلى الخميس، ويلزم تأكيدها أو تغييرها.                                                                                                  |
| Header, draft                | Draft. Your changes are not published yet.                                                                                                                                                                                      | مسودة. تغييراتك لم تُنشر بعد.                                                                                                                              |
| Header, published            | Version {n}, published on {date}                                                                                                                                                                                                | الإصدار {n}، نُشر في {date}                                                                                                                                |
| Publish dialog               | Publish version {n}? From now on, everyone who uses this template gets this version. What was already created does not change.                                                                                                  | نشر الإصدار {n}؟ من الآن يحصل كل من يستخدم هذا القالب على هذا الإصدار، وما أُنشئ من قبل لا يتغير.                                                          |
| Publish refused              | {count} things to correct before publishing.                                                                                                                                                                                    | {count} أمور يلزم تصحيحها قبل النشر.                                                                                                                       |
| Draft not saved              | Not saved. Your last changes are still on this page. · Try again                                                                                                                                                                | لم يتم الحفظ. تغييراتك الأخيرة ما زالت في هذه الصفحة. · إعادة المحاولة                                                                                     |
| Draft changed by another     | {person} changed this draft a minute ago. Load that version, or keep yours.                                                                                                                                                     | تغيّرت هذه المسودة قبل دقيقة بتعديل من {person}. يمكنك تحميل تلك النسخة أو الإبقاء على نسختك.                                                              |
| Outline                      | Add a work item · Only when {variable} is {value}                                                                                                                                                                               | إضافة عنصر عمل · فقط إذا كان {variable} هو {value}                                                                                                         |
| Variables tab                | Variables · Add a variable · Name · Help text · Type · Default · Required · Options                                                                                                                                             | المتغيرات · إضافة متغير · الاسم · نص المساعدة · النوع · القيمة الافتراضية · مطلوب · الخيارات                                                               |
| Variable types               | Text · Long text · Number · Money · Date · Person · Choice · Yes or no                                                                                                                                                          | نص · نص طويل · رقم · مبلغ · تاريخ · شخص · اختيار · نعم أو لا                                                                                               |
| Insert hint                  | Type {{ or press "Variable" to put a variable here.                                                                                                                                                                             | لإدراج متغير هنا تُكتب {{ أو يُضغط «متغير».                                                                                                                |
| Variable in use              | "{name}" is used in {count} places. Take it out there first.                                                                                                                                                                    | المتغير «{name}» مستخدم في {count} مواضع، ويلزم حذفه منها أولًا.                                                                                           |
| Date control, kinds          | No date · A fixed date · Worked out                                                                                                                                                                                             | بلا تاريخ · تاريخ ثابت · يُحسب                                                                                                                             |
| Date control, units          | days · weeks · months · years · working days                                                                                                                                                                                    | أيام · أسابيع · أشهر · سنوات · أيام عمل                                                                                                                    |
| Date control, anchors        | The day of creating · The start date · Start of {n} {title} · Due date of {n} {title}                                                                                                                                           | يوم الإنشاء · تاريخ البدء · بداية العنصر {n} {title} · استحقاق العنصر {n} {title}                                                                          |
| Date sentences               | On {anchor} · {count} working days before {anchor} · {count} weeks after {anchor}                                                                                                                                               | في {anchor} · قبل {anchor} بـ {count} أيام عمل · بعد {anchor} بـ {count} أسابيع                                                                            |
| Day off                      | If that is a day off: · Keep it · Next working day · Working day before                                                                                                                                                         | إذا وافق يوم عطلة: · يبقى كما هو · يوم العمل التالي · يوم العمل السابق                                                                                     |
| Typed rule                   | Rule · Write it by hand · For the example values: {date}                                                                                                                                                                        | القاعدة · كتابتها يدويًا · بالقيم التجريبية: {date}                                                                                                        |
| Rule problems                | Use a whole number of days. · {month} has no {day}th. · A date minus a date is not a date. Use DAYS(later, earlier).                                                                                                            | يلزم عدد صحيح من الأيام. · {month} ليس فيه يوم {day}. · طرح تاريخ من تاريخ لا يعطي تاريخًا. تُستخدم DAYS(later, earlier).                                  |
| Circle                       | Work items {a} and {b} take their dates from each other.                                                                                                                                                                        | العنصران {a} و{b} يأخذ كل منهما تاريخه من الآخر.                                                                                                           |
| Start after due              | This would start after it is due.                                                                                                                                                                                               | بهذه القيم يأتي تاريخ البدء بعد تاريخ الاستحقاق.                                                                                                           |
| Preview tab                  | Preview with example values · List · Timeline · Nothing is saved by a preview.                                                                                                                                                  | معاينة بقيم تجريبية · قائمة · مخطط زمني · المعاينة لا تحفظ شيئًا.                                                                                          |
| Window title                 | New from template: {name}                                                                                                                                                                                                       | جديد من القالب: {name}                                                                                                                                     |
| Window columns               | Fill in · What will be created · Start date                                                                                                                                                                                     | البيانات المطلوبة · ما سيُنشأ · تاريخ البدء                                                                                                                |
| Needed                       | "{name}" is needed.                                                                                                                                                                                                             | المتغير «{name}» مطلوب.                                                                                                                                    |
| Empty and optional           | Nobody assigned: {name} is empty. · No date: {name} is empty.                                                                                                                                                                   | بلا مكلَّف لأن «{name}» فارغ. · بلا تاريخ لأن «{name}» فارغ.                                                                                               |
| Left out                     | Left out: the label "{label}" does not exist in {project}.                                                                                                                                                                      | لن يُضاف الوسم «{label}» لأنه غير موجود في {project}.                                                                                                      |
| Missing labels               | Create the {count} missing labels in {project}                                                                                                                                                                                  | إنشاء الوسوم الناقصة ({count}) في {project}                                                                                                                |
| Cannot be assigned           | {person} cannot be assigned in {project}. Choose a member of the project.                                                                                                                                                       | لا يمكن إسناد العمل إلى {person} في {project}. يلزم اختيار أحد أعضاء المشروع.                                                                              |
| Will be added                | {count} people will get the Editor role on the project: {names}.                                                                                                                                                                | سيحصل {count} أشخاص على دور محرّر في المشروع: {names}.                                                                                                     |
| Create button                | Create {count} work items · Creating…                                                                                                                                                                                           | إنشاء {count} عناصر عمل · جارٍ الإنشاء…                                                                                                                    |
| Created, toast               | Created {ref} and {count} sub-items. · Open                                                                                                                                                                                     | أُنشئ {ref} مع {count} عناصر فرعية. · فتح                                                                                                                  |
| Creating in the background   | Creating. {done} of {total} done. You can close this window; you are told when it has finished.                                                                                                                                 | الإنشاء جارٍ. اكتمل {done} من {total}. يمكنك إغلاق النافذة، وسيصلك إشعار عند الانتهاء.                                                                     |
| Cannot create here           | You cannot add work items to {project}.                                                                                                                                                                                         | لا يمكنك إضافة عناصر عمل إلى {project}.                                                                                                                    |
| Many, first line             | Paste rows from a spreadsheet, or type. One row creates one work item with its sub-items.                                                                                                                                       | يمكن لصق صفوف من جدول بيانات أو الكتابة مباشرة. كل صف ينشئ عنصر عمل واحدًا مع عناصره الفرعية.                                                              |
| Many, row actions            | Add a row · Fill down · Remove the row · Preview of row {n}                                                                                                                                                                     | إضافة صف · تعبئة لأسفل · حذف الصف · معاينة الصف {n}                                                                                                        |
| Many, footer                 | {rows} rows, {items} work items so far. {cells} cells need correcting. · Create {rows}                                                                                                                                          | {rows} صفوف و{items} عناصر عمل حتى الآن. {cells} خلايا تحتاج إلى تصحيح. · إنشاء {rows}                                                                     |
| Cell: nobody                 | Nobody is called "{text}". Use the email address.                                                                                                                                                                               | لا أحد باسم «{text}». يلزم عنوان البريد الإلكتروني.                                                                                                        |
| Cell: two people             | Two people are called {text}. Use the email address.                                                                                                                                                                            | يوجد شخصان باسم {text}. يلزم عنوان البريد الإلكتروني.                                                                                                      |
| Cell: date                   | Write the date as 2027-01-19 or 19/01/2027.                                                                                                                                                                                     | يُكتب التاريخ هكذا: 2027-01-19 أو 19/01/2027.                                                                                                              |
| Cell: choice                 | "{text}" is not one of: {options}.                                                                                                                                                                                              | «{text}» ليس من الخيارات: {options}.                                                                                                                       |
| Cell: number                 | Write a number, for example 1850.                                                                                                                                                                                               | يُكتب رقم، مثلًا 1850.                                                                                                                                     |
| Cell: code                   | The code {code} is taken.                                                                                                                                                                                                       | الرمز {code} مستخدم.                                                                                                                                       |
| Cell: title too long         | This title would be {count} characters. The limit is 255.                                                                                                                                                                       | سيبلغ هذا العنوان {count} حرفًا، والحد الأقصى 255.                                                                                                         |
| Row states                   | Waiting · Creating · Created · Not created                                                                                                                                                                                      | بالانتظار · جارٍ الإنشاء · أُنشئ · لم يُنشأ                                                                                                                |
| Many, result                 | {done} of {total} created. · Row {n} was not created: {reason} Correct it and create it again. · Create the {count} again                                                                                                       | أُنشئ {done} من {total}. · لم يُنشأ الصف {n}: {reason} بعد تصحيحه يمكن إنشاؤه من جديد. · إنشاء {count} من جديد                                             |
| Too many rows                | {count} rows. One run creates 100 at most.                                                                                                                                                                                      | {count} صفوف، والحد الأقصى في المرة الواحدة 100.                                                                                                           |
| Newer version                | Version {n} was published while this table was open. This run uses version {old}. · Use version {n}                                                                                                                             | نُشر الإصدار {n} وهذا الجدول مفتوح. هذه المرة تستخدم الإصدار {old}. · استخدام الإصدار {n}                                                                  |
| Take back                    | Take back                                                                                                                                                                                                                       | تراجع                                                                                                                                                      |
| Take back, dialog            | Take back what this run created? {count} work items in {project} are deleted. Anything that somebody has changed since stays, with everything of its row. People who were told keep their notice. You can do this until {time}. | التراجع عما أُنشئ؟ تُحذف {count} عناصر عمل من {project}. ما تغيّر بعد الإنشاء يبقى مع كل ما في صفّه، والإشعارات المرسلة لا تُسحب. التراجع متاح حتى {time}. |
| Take back, result            | {undone} rows taken back. {kept} stay. · Row {n} stays: {ref} was changed by {person}.                                                                                                                                          | تم التراجع عن {undone} صفوف، وبقي {kept}. · بقي الصف {n} بسبب تغيير من {person} في {ref}.                                                                  |
| Take back, closed            | This can no longer be taken back. The 24 hours ended on {time}.                                                                                                                                                                 | لم يعد التراجع متاحًا. انتهت مهلة 24 ساعة في {time}.                                                                                                       |
| Save as, title               | Save "{title}" as a template                                                                                                                                                                                                    | حفظ «{title}» كقالب                                                                                                                                        |
| Save as, copied              | Copied: {count} work items with their titles, descriptions, states, priorities, labels and estimates. Dates, as distances from the start.                                                                                       | يُنسخ: {count} عناصر عمل بعناوينها وأوصافها وحالاتها وأولوياتها ووسومها وتقديراتها، وتواريخها كمسافات من تاريخ البدء.                                      |
| Save as, not copied          | Not copied: people ({people}), comments ({comments}), files ({files}), history, and the values of {fields} restricted fields.                                                                                                   | لا يُنسخ: الأشخاص ({people}) والتعليقات ({comments}) والملفات ({files}) والسجل وقيم الحقول المقيّدة ({fields}).                                            |
| Save as, option              | Turn the {count} people into variables                                                                                                                                                                                          | تحويل الأشخاص ({count}) إلى متغيرات                                                                                                                        |
| Save as, foot and button     | The template is private until you share it. · Save template                                                                                                                                                                     | القالب خاص إلى أن تتم مشاركته. · حفظ القالب                                                                                                                |
| Saved, toast                 | Saved as a template. · Open the template                                                                                                                                                                                        | تم الحفظ كقالب. · فتح القالب                                                                                                                               |
| Share, heading               | Who can use this template · Members of these projects                                                                                                                                                                           | من يستطيع استخدام هذا القالب · أعضاء هذه المشاريع                                                                                                          |
| Share, first line            | Sharing lets people read and use the template. It gives no access to any project or work item.                                                                                                                                  | المشاركة تتيح قراءة القالب واستخدامه، ولا تمنح وصولًا إلى أي مشروع أو عنصر عمل.                                                                            |
| Share, from a project        | This template was saved from {project}. Its managers are told when you share it with people who cannot open that project.                                                                                                       | حُفظ هذا القالب من {project}، ويُبلَّغ مديروه عند مشاركته مع من لا يستطيع فتح ذلك المشروع.                                                                 |
| Share, a name inside         | Everyone who can use this template will see the name {person}.                                                                                                                                                                  | كل من يستطيع استخدام هذا القالب سيرى اسم {person}.                                                                                                         |
| Delete dialog                | Delete "{name}"? Nobody can use it any more. What was created from it stays as it is.                                                                                                                                           | حذف «{name}»؟ لن يتمكن أحد من استخدامه بعد ذلك، وما أُنشئ منه يبقى كما هو.                                                                                 |
| Delete, with schedules       | {count} schedules use this template. They are paused.                                                                                                                                                                           | {count} جداول تكرار تستخدم هذا القالب، وستتوقف.                                                                                                            |
| Made from, with name         | Made from the template {name}, version {n}, by {person} on {date}.                                                                                                                                                              | أُنشئ من القالب {name}، الإصدار {n}، من {person} في {date}.                                                                                                |
| Made from, without           | Made from a template by {person} on {date}.                                                                                                                                                                                     | أُنشئ من قالب، من {person} في {date}.                                                                                                                      |
| Repeats row                  | Repeats · Does not repeat · Every month on day {day}, next on {date}                                                                                                                                                            | التكرار · لا يتكرر · كل شهر في اليوم {day}، والقادم في {date}                                                                                              |
| Repeat dialog                | Create it again · {count} days after the last one is finished · Create it {count} days before its start · Created as {person}, with what {person} may do.                                                                       | إنشاؤه من جديد · بعد {count} أيام من انتهاء السابق · يُنشأ قبل بدايته بـ {count} أيام · يُنشأ باسم {person} وبما يُتاح له من صلاحيات.                      |
| Schedule paused              | Paused: {person} can no longer add work items to {project}. · Paused: the template was deleted. · Paused after three runs that failed.                                                                                          | متوقف: لم تعد إضافة عناصر عمل إلى {project} متاحة للحساب {person}. · متوقف: حُذف القالب. · متوقف بعد ثلاث محاولات لم تكتمل.                                |
| Working days section         | Working days · The week starts on · Holidays · Templates and time targets count working days with this.                                                                                                                         | أيام العمل · أول أيام الأسبوع · العطل · تُحسب بها أيام العمل في القوالب والمدد المستهدفة.                                                                  |
| Phone                        | Open this on a wider screen to change the template. You can read and use it here.                                                                                                                                               | يلزم فتح هذه الصفحة على شاشة أعرض لتعديل القالب، ويمكنك هنا قراءته واستخدامه.                                                                              |
| Notice: assigned             | {person} created {count} work items for you in {project} from a template.                                                                                                                                                       | {count} عناصر عمل جديدة لك في {project}، من إنشاء {person} عبر قالب.                                                                                       |
| Notice: run finished         | {done} of {total} created from {name}. · Open the result                                                                                                                                                                        | أُنشئ {done} من {total} من القالب {name}. · فتح النتيجة                                                                                                    |
| Notice: left the project     | {person} shared a template that was saved from {project} with {audience}. It holds the titles and descriptions of {count} work items, and no people, comments or files.                                                         | مشاركة من {person} لقالب حُفظ من {project} مع {audience}. يضم القالب عناوين {count} عناصر عمل وأوصافها، دون أشخاص أو تعليقات أو ملفات.                     |
| Notice: schedule paused      | The schedule "{name}" in {project} is paused. {reason}                                                                                                                                                                          | توقف جدول التكرار «{name}» في {project}. {reason}                                                                                                          |

### 8.26 People and roles of a place, and moving a place (FR-04.3, 04.5, 04.15 to 04.18, FR-36.9 to 36.12) · structure picture, screens 2 and 6

**People and roles** is one window for every place: the organization, a department, a folder, a project, a list, a request type and an issue type. It opens from the three-dots menu in the sidebar and from Plane's project settings, where it takes the place of the Members page. It is Plane's modal at its large size with Plane's table rows.

- **A row:** the person, team or department, the role as a dropdown, and where the role comes from: "Here", or "From IT" as a link to that place's window. A row that comes from above cannot be changed here; its dropdown is absent.
- **"Add people"** opens the AudiencePicker (8.11) and a role dropdown that offers only roles the person may give here (their own keys, and for the organization only Admin, Requester, Reader and Editor). A role nobody may give on the organization is absent there, not greyed.
- **The line on top** says in one sentence what a role on this place reaches: "A role on IT also holds for everything inside IT, also for what is added later."
- **The default of a department** is the first row: "Everyone in IT · Reader". Its Manager changes or removes it like any row.
- **"Why"** on a row opens the AccessExplainer (8.12) for that person.
- **A request or issue type** shows four fixed questions over the same rows: who may send, who resolves, who may read all of them, who builds. Approvers are listed read-only with "From the approval steps".
- **States.** Loading: Plane's table skeleton. Saving a row: its dropdown shows a spinner; a refused change says why in the row ("You cannot give a role that holds more than yours."). The last Manager cannot be removed: "A place needs a manager. Name another one first." Empty cannot happen: a place always has a Manager or the organization's admins.
- **Below 640 px** the window is a full-screen sheet and a row is two lines.

**Moving** opens from "Move to" in the three-dots menu, and from a drop on another department or folder.

1. Choose the target in the tree; places the person may not move into are absent.
2. The window shows what changes before anything happens: who gains access, who loses it, who keeps it, each as a count with the names under it, and where it applies the statuses that are mapped and the labels that stay or go. A line that comes from a place the person may not see is counted and not named.
3. "Move" does it. When something changed in between, the window says "Something changed while you were reading. Look again." and shows the new preview.

A move of a project to a place where nobody gains or loses says so in one line and needs one press. After a move, the managers of both places are told in their inbox.

| Text         | English                                                                              | Arabic                                                        |
| ------------ | ------------------------------------------------------------------------------------ | ------------------------------------------------------------- |
| Window title | People and roles of {place}                                                          | الأشخاص والأدوار في {place}                                   |
| Comes from   | From {place}                                                                         | من {place}                                                    |
| Add          | Add people                                                                           | إضافة أشخاص                                                   |
| Flow line    | A role on {place} also holds for everything inside it, also for what is added later. | الدور في {place} يسري على كل ما بداخله، وعلى ما يُضاف لاحقًا. |
| Move title   | Move {name}                                                                          | نقل {name}                                                    |
| Gain         | {count} people will gain access                                                      | سيحصل {count} أشخاص على الوصول                                |
| Lose         | {count} people will lose access                                                      | سيفقد {count} أشخاص الوصول                                    |
| Nobody       | Nobody gains or loses access.                                                        | لا أحد يحصل على وصول أو يفقده.                                |
| Button       | Move                                                                                 | نقل                                                           |
| Changed      | Something changed while you were reading. Look again.                                | تغيّر شيء أثناء القراءة. راجِع المعاينة من جديد.              |

### 8.27 Approval steps: alternative, time target, handing over (FR-12.2, 12.11, 12.14 to 12.17) · structure picture, screen 3

Extends the Approval tab of the request type builder (8.10). A step is a card in an ordered list, as before, with three more parts:

- **Alternative:** an AudiencePicker limited to people and teams, "Who decides when this step is handed over or has nobody left".
- **Time target:** a number and a unit (working hours or days). Under it the sentence that it produces: "The approver is reminded after 1 day. After 2 days the step shows as late."
- **Hand over when late:** a switch that can be turned on only with a time target. Its help line: "After 2 days the alternative is asked as well. Nobody is approved automatically." Without an alternative it names the managers of the department instead.
- On a request (8.4) the route shows a late step with the danger colour and "Late by 1 day"; after handing over, "Handed over to Finance approvers on 12 Dec". The approvers and the people it was handed to can all decide; one decision by somebody it was handed to settles the step.
- **Phone:** the builder is read-only below 768 px, as before.

### 8.28 Team and assignees (FR-38) · structure picture, screen 5

- **On a work item and a request:** one row "Team" above the assignees in the Properties panel and the peek view, and one chip in the New work item window. The dropdown lists only the teams that can do the work in that place. With a team and no assignee the row shows "Nobody has taken it" and the button "Take it"; with assignees, "Join" for a member of the team who is not one of them, and "Leave" for one who is.
- **Your work, tab "My teams":** one group per team the person is in, with what waits for that team and is not finished: tasks and requests in the same rows as "Assigned to me" and "To resolve", unassigned first. The count on the tab is what nobody has taken. The block on the overview shows the first five.
- **In lists and boards:** "Team" is a column, a filter and a grouping like any property.
- **States.** A person in no team has no tab and no block. Empty tab: "Nothing waits for your teams." Two people take at once: the second sees "Mona Aziz took it a moment ago." with "Join".

### 8.29 Dashboards (FR-20) · structure picture, screen 7

One page in the sidebar with the tabs Mine, Shared with me and Ready-made, in Plane's list page parts; a project and a list have a tab "Dashboards" with their own. 8.19 stays as the description of the editor drawer and the filter row; what it calls a card is a widget on screen.

- **The grid:** 12 columns, rows of 92 px. A widget is moved by its header and resized by its end edge, its bottom edge and its corner. While the pointer moves, an outline shows where the widget will land and the others make room only then. Below 768 px: one column, no handles.
- **Without a pointer:** the header takes focus; arrow keys move by one cell, Shift and arrow keys resize, and the widget's menu has Move up, Move down, Wider, Narrower, Taller, Shorter. The new place is announced.
- **"Add a widget"** opens a gallery grouped by kind (number, chart, table, task list, calendar, goal, text) with a small preview of each; choosing one opens the editor drawer of 8.19.
- **Ready-made** lists dashboards that come with the product, and "Analytics: Overview" and "Analytics: Work items", which open Plane's two pages. "Copy" makes the person's own from a ready-made one.
- **States.** Empty Mine: "You have no dashboard yet." with "New dashboard" and "Look at the ready-made ones". A widget whose source the viewer may not read shows "You cannot see the data of this widget." in its frame. Loading: the frames with Plane's skeleton. Saving a layout that changed elsewhere: "This dashboard was changed by someone else. It was loaded again."

### 8.30 Statuses by group (FR-37) · structure picture, screen 8

"Statuses" is a page of the organization's settings and a tab of a department's settings; a project's States page (Plane's) shows the set it uses.

- **A set** is drawn as Plane draws a project's states: six groups in order (Backlog, Todo, In progress, Blocked, Done, Cancelled), each with its statuses, "+" per group, drag to reorder inside a group, colour, the default mark. Names have an English and an Arabic field.
- **A project that uses a shared set** shows it read-only with one line: "These statuses come from the set {name} of {place}." and, for whoever may change it, "Open the set". "Use another set" opens the mapping: each status of today beside the status it becomes, with the number of work items, and a dropdown where no status of the same group exists.
- **Deleting a status in use** asks where its work items go, with the number.
- **Blocked** has its own icon and the warning colour family (section 4). It counts as unfinished everywhere.
- **States.** A set needs one status in Todo and one in Done; removing the last one is refused with that sentence. Loading: Plane's states skeleton.

### 8.31 Departments and teams, a team's page, joining (FR-03) · structure picture, screen 9

- **Settings, "Departments and teams":** Plane's settings list. Departments as rows that open their settings; under "Teams of the organization" and under each department its teams with the number of members and the leads.
- **A team's page:** members with a "Lead" mark, "Add people" for a lead, the places where the team has a role (read-only, with links for whoever may open them), and what waits for the team. A team without a lead says who decides instead: "No lead. The managers of IT decide."
- **Invite link** (leads): "Create a link" shows it once with "Copy" and the date it ends, seven days later; "End the link" ends it at once. One line says who can use it: "Works for people with an address at {domains}. You approve each one."
- **Waiting to join:** a list on the team's page with "Approve" and "Decline" per row, and a notice in the lead's inbox.
- **The page behind the link** (before sign-in): the organization's logo and name, "Sign in to ask to join a team." and the sign-in methods. It never names the team. After sign-in: "Your request to join {team} waits for its lead." A person from another address: "This link works only for people of {organization}."
- **Asking to join:** in the profile menu "Teams", a list of the teams that allow it with "Ask to join".

### 8.32 Floating stickies (FR-35)

A sticky's menu has "Pin". A pinned sticky leaves the Stickies page and floats over every page and window, above panels and below toasts.

- **Move** it by its top bar: while it is dragged, an outline shows where it will land, and it stays inside the window. **Resize** by the corner, within a smallest and a largest size. **Fold** to its top bar with the first line of text. **Hide all** and show them again with one button beside the assistant's, which carries the number of pinned stickies.
- **Unpin** puts it back on the Stickies page. At most ten are pinned; the eleventh says "Ten stickies are pinned. Unpin one first."
- On a phone pinned stickies are folded in one stack at the bottom and open one at a time. In Arabic the place mirrors.
- Keyboard: the sticky's bar takes focus; arrow keys move it, Shift and arrow keys resize it, Escape folds it.

### 8.33 A dashboard as PDF (FR-20.12, FR-20.18, FR-20.19)

"Export PDF" in the dashboard's header, beside "Edit", for everyone who may view it (the header in 8.19 already shows it).

- **The menu:** "Page size" with A4 and Letter, "Orientation" with Landscape and Portrait, and the button "Download PDF". The last choice is remembered in this browser.
- **While it is made:** the button says "Preparing PDF…" and cannot be pressed again; the page stays usable.
- **The file:** named "{dashboard} {date}.pdf". The first page carries the organization's logo and name in its colour, the dashboard's name, its filters and "Data read at {time}"; every page has "Page 1 of 3" at the foot. Widgets keep their order and widths; charts are sharp at any zoom. In Arabic the whole file reads from right to left.
- **States.** A refusal from the server: toast "The PDF could not be made. Try again in a minute." A widget without numbers yet says so in its frame, in the file as on screen.

### 8.34 A list or view as Excel (FR-28.2, FR-28.5 to FR-28.8)

"Export" in the header of a project's or list's work items, a cycle, a module, a project view and a workspace view, in every layout. Plane's header keeps its own buttons; ours stands before "Filters" as a small labelled button "Export" with the export icon.

- **The menu:** "Excel (.xlsx)" and "CSV". One line under them: "Exports the {count} work items shown, with the columns that are switched on." The count is the one the list shows. With none shown: "No work items are shown, so the file will have only the column names."
- **While it is made:** a toast "Preparing your file…", replaced by the browser's download. A refusal turns the toast into "The file could not be made" with the server's reason.
- **The file:** named "{project or view} {date}.xlsx". First the ID and the title, then the switched-on columns in the table's order, with the names the screen uses; the first row stays in view and has filters.
- **Too many rows:** "{count} work items match. Narrow the filters to 20,000 or fewer and export again."
- **On a phone** the button shows where Plane shows its own Filters button. The project, cycle and module headers hide those on a phone, so there the export is for a larger screen for now.

### 8.35 A department's home page (FR-39, proposed)

The department's name in the sidebar opens the page; the arrow beside it still opens and closes its branch. The page uses Plane's page header with the department's name and icon, and one column of sections, at most 960 px wide.

- **About:** the text in the person's language, under the header. "Edit" for its managers turns it into one text box per language.
- **Quick links:** tiles like the Shortcuts on Home (Plane's link block), opening in a new tab. Managers get "Add link" and a drag handle; the editor is the one branding already uses.
- **Pinned docs:** rows like Plane's page list: the page's name, its project, the last change. "Pin a doc" opens a picker that searches the Pages of the department's projects and lists.
- **What you can ask for:** the request types the person may submit, as the tiles of the "New request" widget; each opens the New request window on that type.
- **Places:** the department's folders, projects and lists that the person may open, as in the sidebar.
- **States.** Nothing added yet, for a manager: "Give people one place to start: add a short description, the links they need and the docs to read first." with the three buttons; for anyone else only the sections with content, or "Nothing here yet." Loading: Plane's skeleton.

## 9. AI screens (FR-31, FR-32) · mockup 9

The organization's server is small. A first answer can take a minute while the model loads, and a long one several minutes. Every AI screen is designed around four moments: waiting, writing, stopping and failing. Three rules hold everywhere.

1. **Nothing is sent without a press.** Only the selected text and the instruction go to the server (FR-31.9). A line in the popover says so and names the organization.
2. **Nothing is inserted or saved without a second press.** Text needs "Replace selection" or "Insert below" (FR-31.10). Proposals need "Create" (FR-32.7).
3. **When AI is off, no AI button, command or menu entry exists** (FR-31.8). There are no disabled buttons and no hints.

### 9.1 Settings

The page "AI" in the workspace settings (`apps/web/orgdesk/ai/settings.tsx`). Section 10, point 3 says who can open it.

| Field                                  | Behaviour                                                                                                                                                                                                                                                                                                                                                                                                                                         | FR                |
| -------------------------------------- | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- | ----------------- |
| "AI help" switch                       | Applies at once, without "Save changes". Off hides every AI button. The other fields stay filled.                                                                                                                                                                                                                                                                                                                                                 | 31.8              |
| Server address                         | Any address that speaks the OpenAI format. On blur the address is checked. If it is on the public internet, the field gets a warning border and "This address is on the public internet. Text people send will leave your network." Saving then asks once to confirm.                                                                                                                                                                             | 31.1, 31.13       |
| Access key, if the server asks for one | Optional. A saved key shows as "Saved. Type a new key to replace it." and is never shown again. Changing the address deletes the key, and the help text says so before it happens.                                                                                                                                                                                                                                                                | 31.2, 31.6, 31.12 |
| Model                                  | A list read from the server, with "Read the list again". If the server gives no list, the field takes a typed name. If the saved model is gone, the field has a danger border and "The server no longer has this model. Choose another one." A person who asks the AI meanwhile is told that it gives no answer.                                                                                                                                  | 31.3              |
| Stop waiting after                     | Seconds, default 120. Help: "A slow server needs a long wait. People can stop sooner."                                                                                                                                                                                                                                                                                                                                                            | 31.14, review     |
| Each person can ask                    | Times an hour, default 30.                                                                                                                                                                                                                                                                                                                                                                                                                        | review            |
| Send a test                            | Sends one short question. Result in a panel under the buttons: "It works. {model} answered in 14 seconds. The first words arrived after 9 seconds." or a plain failure: "The server did not answer. Nothing is listening at {address}. Check the address and that the AI server is running, then send the test again." Other failures: wrong key, model not found, answer cut off. While it runs: "Waiting for the server… 9 seconds", with Stop. | 31.4              |
| Save changes                           | "Changes apply at once. No restart."                                                                                                                                                                                                                                                                                                                                                                                                              | 31.5              |
| Foot line                              | "Changes on this page go to the audit log. The text people send does not."                                                                                                                                                                                                                                                                                                                                                                        | 31.11             |

Removed from the page: the heading "OpenAI", the links to OpenAI, and the banner that asks to contact Plane.

### 9.2 AI help while writing (FR-31.7 to 31.10, 31.14)

Extends the two places where Plane already has AI: the AI button in the description box of the New work item window and of the item page (`C/core/modals/gpt-assistant-popover.tsx`), and the AI menu of the page editor (`C/pages/editor/ai/menu.tsx`). Plane's "I'm feeling lucky" button opens the same popover with the instruction filled in, so it no longer writes into the description by itself.

The popover, top to bottom: the selected text, clamped to two lines, with its word count; ready-made instructions as chips (Improve the writing, Make it shorter, Fix spelling, Translate to Arabic or to English, whichever the text is not); the instruction field; the line about where the text goes; the response area; the buttons. Plane's sentence about "a 3rd party service" is replaced, because the server is the organization's own.

| Moment        | Response area                                                                                                                                                                                                             | Buttons                                             |
| ------------- | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- | --------------------------------------------------- |
| Before        | Empty                                                                                                                                                                                                                     | Close, Generate                                     |
| Waiting       | A spinner and "Waiting for the AI server. 12 seconds so far." After 10 seconds a second line: "The first answer after a pause can take a minute while the model loads." If others are ahead: "2 people are ahead of you." | Stop                                                |
| Writing       | "Response, still being written. 34 seconds so far." and the text as it arrives, with a caret. The area grows to 8 lines, then scrolls and follows the last line unless the person scrolls up.                             | Stop                                                |
| Done          | "Response. Took 51 seconds." and the text                                                                                                                                                                                 | Discard, Try again, Insert below, Replace selection |
| Stopped       | "You stopped it after 34 seconds. This is what was written."                                                                                                                                                              | Discard, Try again, Insert below                    |
| Failed        | "The AI server did not answer within 2 minutes. Your text has not been changed. Try again, or ask the person who looks after the server."                                                                                 | Close, Try again                                    |
| Too long      | "This is too much text for the AI server: about 9,400 words, and it takes 6,000. Select less text and try again." The check runs before anything is sent.                                                                 | Close                                               |
| Limit reached | "You have asked 30 times this hour. Try again after 14:00."                                                                                                                                                               | Close                                               |

- The answer is plain text and simple formatting only. HTML and images in an answer are removed, and the model's reasoning is never shown (FR-31 edge cases).
- Closing the popover while it writes stops the request. Escape asks nothing; the text was never inserted.
- The response area is a live region that announces "Writing" once and "Done" once, not every word.
- In Arabic the popover mirrors, and an English answer inside it keeps its own direction.

### 9.3 The assistant and its proposal list (FR-32)

**Changed on 2026-12-17 for SRS 1.6.** Section 9.4 replaces the entry table and the proposal list below: FR-34 makes the assistant one panel with one confirmation window, and FR-32.11 was reworded. They are left here so that the change can be followed, and they are not built. What still holds from this section is named at the end of 9.4.

The assistant has no page. It opened from places Plane already has (FR-32.11 as it was).

| Where                         | Entry                                                                                          | What it does                                                                                        | FR         |
| ----------------------------- | ---------------------------------------------------------------------------------------------- | --------------------------------------------------------------------------------------------------- | ---------- |
| New work item window          | The AI button offers "Turn these notes into work items" when the description has several lines | The body becomes the proposal list                                                                  | 32.1       |
| Item page                     | AI button in the toolbar: "Propose sub-work items", "Summarize"                                | Proposal list in a dialog; summary in the popover of 9.2, with "Add as comment"                     | 32.2, 32.3 |
| Command menu                  | "Ask about your work", "Turn notes into work items"                                            | A question becomes a filter and its result; notes open the window                                   | 32.4, 32.1 |
| Page editor                   | AI menu: "Turn this into work items"                                                           | Opens the window with the selection as notes                                                        | 32.1       |
| Cycle and project headers     | "Summarize" in the page menu                                                                   | Summary in the popover                                                                              | 32.3       |
| Bulk bar of a list            | "Propose changes"                                                                              | Proposal list of changes                                                                            | 32.6       |
| Home, New request widget (M3) | Typing a need and pressing "Suggest"                                                           | Chooses a request type and fills the form as a draft, marked "Filled in by AI. Check every answer." | 32.5       |

**The proposal list** (AiProposalList) replaces the title and description of the New work item window.

- At the top, the notes in a quiet box, clamped to two lines, with "Edit notes".
- A header: "5 proposals" and "Nothing is saved until you press Create."
- One row per proposal: a tick box, the title as an editable field, then Plane's own chips for priority, person and date. Each chip opens Plane's own dropdown.
- A value the assistant could not match is left empty and marked: the chip has a warning border and a line beside it says why, "Nobody called \"sam\" in this project." A guess is marked the same way: "Your note had a question mark. Confirm the person." (FR-32 edge cases).
- A row can be unticked, edited or removed. "Add a row" adds an empty one.
- Footer: "4 of 5 selected. 2 need a person from you." and "Create 4 work items". Rows that still need a required value block Create, and focus moves to the first of them.
- After Create, a toast lists the new codes. Each item's activity says "Made with AI help" (FR-32.10).

| Moment           | What the person sees                                                                                                                                                                               |
| ---------------- | -------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| Waiting          | The notes box and "Reading your notes. 12 seconds so far." with Stop                                                                                                                               |
| Arriving         | Rows appear one at a time. A status row under them: "Writing proposal 4. 48 seconds so far. You can already edit the ones above." with Stop. Create is enabled for the rows that are there.        |
| Stopped          | The rows that arrived stay.                                                                                                                                                                        |
| Slow             | After 60 seconds: "This is taking long. You can close this window and carry on. You will be told when the proposals are ready." Closing keeps the run; a notice in the inbox opens the list again. |
| Malformed answer | "The AI server's answer could not be read, so nothing was proposed. Your notes are unchanged." with Try again. Nothing is saved.                                                                   |
| Notes too long   | "The AI server read the first 2,100 of your 3,400 words. Proposals cover that part only." above the list                                                                                           |
| Failed           | The same message as 9.2                                                                                                                                                                            |

**A question in the command menu.** The answer is one of Plane's filters, shown as filter chips that can be changed, then the count and the first rows. "Open in the IT queue" and "Save as a view" are the two buttons. One line says: "The filter gives the result, not the AI. It shows only requests you can open." If the question cannot be turned into a filter: "This could not be turned into a filter. Try naming a status, a person or a date."

**What the assistant never offers** (FR-32.9): approving, rejecting, sending back, sending a request, deleting, or changing people, roles and settings. These are not in any list, not even disabled. A bulk proposal that would need one of them says: "The assistant cannot do this. You can do it yourself from the request."

### 9.4 The assistant: button, panel and confirmation window (FR-34) · mockup `mockups/assistant.html`

Added on 2026-12-17 for SRS 1.6. Steps, addresses and threats are in `design.md` section 11.13. This section replaces the entry table and the proposal list of 9.3: there is one assistant, one panel and one window in which a plan is confirmed. The three rules at the top of section 9 hold, and the second one becomes: nothing is done without Confirm.

**Lives in:** `apps/web/orgdesk/assistant/`, mounted once through Plane's `GlobalModals` (`C/common/modal/global.tsx`), so it is on every page behind sign-in. One command in Plane's command menu.

**What is new, and why Plane has nothing for it.** Plane has no AI panel in this edition, and its one floating button, the sticky button (`C/stickies/action-bar.tsx`), is mounted nowhere. So three parts join the list of 6.2, each made of propel's components.

| Part                | Made of                                                                                                                                                                                                                            | Why not something of Plane's                                                                                           |
| ------------------- | ---------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- | ---------------------------------------------------------------------------------------------------------------------- |
| **AssistantButton** | propel `IconButton` in a `Tooltip`, with `CircularProgress` around it while a plan is made                                                                                                                                         | Plane has no button that stays on every page                                                                           |
| **AssistantPanel**  | propel `Drawer`, `variant="overlay"`, `side="end"`, `size="sm"` (358 px), not modal, without a backdrop; `DrawerHeader`, `DrawerBody`, `DrawerFooter`; `TextArea`; `Pill` for the examples; `Banner` for failures                  | A dialog would block the page, and a popover closes when the page is pressed. The person must be able to go on working |
| **PlanWindow**      | propel `Dialog` (modal); `Checkbox` with its half-checked sign for "Select all" and one per action; Plane's own dropdowns for project, state, priority, member, date, label, cycle and module (`C/dropdowns/`); `Banner`; `Button` | Plane has no list of changes to confirm. This replaces `AiProposalList` in 6.2                                         |

**Where the button is.** Chosen, as the owner asked: the bottom corner at the end side, 16 px from both edges (right in English, left in Arabic). It is 40 px round, `bg-surface-1` with `border-subtle` and `shadow-overlay-100`, and carries propel's `AiStar1Outline` icon, the one our AI buttons already use (`orgdesk/ai/description-ai.tsx`), in the accent text colour. The alternative is one more icon in the top bar, beside the inbox and the help menu: nothing else lives there, so it collides with no toast, no bar and no comment box, and it is where Plane keeps its other tools for the whole app. It is not chosen because the owner asked for the corner, and because section 3 keeps the top bar free of permanent additions.

**What else is in that corner, and how they live together.**

| Already there                                                         | Checked in                                                                                                      | Rule                                                                                                                                                                                                          |
| --------------------------------------------------------------------- | --------------------------------------------------------------------------------------------------------------- | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| Toasts                                                                | propel's toast container is `fixed inset-e-4 bottom-4 z-60 w-85`                                                | While the button is on screen, toasts sit 56 px higher, above it. While the panel is open at 1000 px or more, toasts sit beside the panel, at its start side. One rule in `apps/web/orgdesk/styles/index.css` |
| DecisionBar, "Is it fixed?" and other request bars                    | `orgdesk/components/requests/detail/actions.tsx`: in the page flow, at the bottom of the request panel and page | The bar tells its height through the hook `useBottomEdge`, and the button rises by that much. It never covers one of the three decisions                                                                      |
| "New work item" rows at the bottom of list, board, table and timeline | `sticky bottom-0` inside the layout; their text is at the start side                                            | Nothing. The button is at the end side, over the empty part of the row                                                                                                                                        |
| Plane's peek view                                                     | Half the main area at the end side                                                                              | The button floats over its bottom corner. A request's bar lifts it (row 2). A comment box in the page flow scrolls under it                                                                                   |
| The comment box on a phone                                            | `C/comments/comment-create.tsx:94`: pinned to the bottom below 640 px                                           | On a phone the button is hidden while any text field has focus                                                                                                                                                |
| The page editor                                                       | Text can run to the corner in full width                                                                        | Nothing is hidden for good, because the page scrolls. The button has no label that could be read as part of the text                                                                                          |
| Plane's own windows and menus                                         | Modal, above everything                                                                                         | The button and the panel lie under every modal window. Our confirmation window is such a window                                                                                                               |

**The button's states.** Never by colour alone (12.3).

| State                              | Looks                                                                    | Name for a screen reader                                                               |
| ---------------------------------- | ------------------------------------------------------------------------ | -------------------------------------------------------------------------------------- |
| Idle                               | The icon                                                                 | "Assistant"                                                                            |
| A plan is being made, panel closed | A progress ring around the icon; the tooltip counts                      | "Assistant. Waiting for the AI server. 48 seconds so far." Said once, not every second |
| Ready, panel closed                | A dot with a check mark at the top end corner of the button, and a toast | "Assistant. Your plan is ready."                                                       |
| Failed, panel closed               | A dot with an exclamation mark                                           | "Assistant. The AI server did not answer."                                             |
| Panel open                         | The button is gone; the panel has its own close button                   |                                                                                        |
| AI off                             | No button, no command, no keys (FR-34.5)                                 |                                                                                        |

**The panel.**

```
+-- Assistant ------------------------------ [New conversation] [x] --+
| Answers come from Northwind's AI server.                            |
| Nothing is changed until you confirm.                               |
|---------------------------------------------------------------------|
|                          take all my stickies and organize it as    |
|                          organized tasks for example, and put the   |
|                          first two as on progress. and complete     |
|                          the last two                               |
|                                                                     |
| Taken as an instruction.   Search the help instead · Find work …    |
| Read: 5 of your 5 stickies.                                         |
| 1  Create a work item  Call the print shop about the late boxes     |
|    In progress                                                      |
| 2  Create a work item  Collect banner sizes for the fair            |
|    In progress                                                      |
| 3  Create a work item  Book the van for Thursday                    |
|    Todo                                                             |
| (o) The plan is being written. Action 3 has arrived.                |
|     96 seconds so far.                                     [Stop]   |
|---------------------------------------------------------------------|
| [ An instruction or a question                              ] [Send]|
| This conversation is kept in this tab only.                         |
+---------------------------------------------------------------------+
```

- **Empty.** One line, "Say what you need. For example:", and three examples as `Pill`s that fill the field when pressed. The examples follow the page: on a work item "Summarize this work item" and "Split this into sub-work items"; on a list "Change these work items"; on the Stickies page and on Home "Turn my stickies into tasks"; everywhere "What is overdue for me?" and "How do I send a request?". If the last plan ran within 24 hours and its results were never shown, one line offers them: "Your last plan ran at 10:42: 4 done, 1 not done." with "Show".
- **The person's sentence** is at the end side in a quiet box (`bg-layer-1`), `dir="auto"`. **What the assistant says** is at the start side without a box: plain text, never a picture, never a link from the answer itself (FR-34.37). No avatar, no name, no "I" (`voice.md`).
- **The kind line** under each sentence says what it was taken for and offers the other two as text buttons (FR-34.6).
- **A how-to answer** shows the help text at once under "From the help:", with "Open Personal tasks" as a link when the person can open that page. On a fast server a short answer is written above it; otherwise "Write a short answer" is offered. No fitting text: "No help text fits this question. {support contact} can help."
- **A question about work** shows the filter as Plane's filter chips, the count and first ten rows from Plane's own list address, "Open the list" and "Save as a view", and the line "The filter gives the result, not the AI. It shows only work items you can open." (9.3).
- **A plan** is read-only in the panel: a numbered list of what will be proposed, arriving one by one (FR-34.40). Under it "5 actions proposed. Nothing is done until you confirm." and the primary button "Review and confirm". Nothing can be confirmed in the panel itself.
- **After a run** the panel lists the results, each with its link, and they stay in the conversation.
- **The footer:** a field that grows to four lines, "Send" (Enter sends, Shift and Enter makes a new line), and while the AI server works "Stop" in its place. One sentence at a time. Under the field: "This conversation is kept in this tab only. It is gone when you reload or sign out."

| Moment              | What the panel shows                                                                                                                                                                                                            |
| ------------------- | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| Waiting             | "Waiting for the AI server. 12 seconds so far." After 10 seconds the line about a model that loads (9.2). If others are ahead: "2 people are ahead of you." Stop                                                                |
| A slow server       | Before sending, on a server the test called slow: "A plan takes about 3 minutes on this server." After 60 seconds of waiting: "You can close this panel and go on working. You are told when the plan is ready."                |
| Arriving            | Actions appear one by one. "The plan is being written. Action 3 has arrived. 96 seconds so far." Stop                                                                                                                           |
| Ready               | "5 actions proposed. Nothing is done until you confirm." and "Review and confirm". With the panel closed: a toast, "Your plan is ready: 5 actions. Nothing is done until you confirm.", with "Open", and the mark on the button |
| Stopped             | The actions that had arrived stay, with "You stopped it after 96 seconds. 3 actions were ready." and "Review and confirm"                                                                                                       |
| Cut short           | "The answer was cut short after 10 minutes. 3 actions are ready."                                                                                                                                                               |
| Not everything read | "Read: 20 of your 34 stickies. Ask again for the others."                                                                                                                                                                       |
| Some dropped        | "2 proposals were left out because they could not be checked."                                                                                                                                                                  |
| Unreadable          | "The AI server's answer could not be read, so nothing was proposed." with "Try again"                                                                                                                                           |
| Nothing found       | "Nothing that fits was found among the things you can open."                                                                                                                                                                    |
| Cannot do           | One fixed sentence, such as "The assistant does not delete. You can delete a sticky yourself on the Stickies page."                                                                                                             |
| No answer           | "The AI server did not answer within 2 minutes. Nothing was changed." with "Try again"                                                                                                                                          |
| Too long            | "This is about 1,900 words, and the AI server takes 900. Shorten it and send again." Before anything is sent                                                                                                                    |
| Limit reached       | "You have asked 30 times this hour. Try again after 14:00."                                                                                                                                                                     |

**The confirmation window.** Two layouts were weighed. **Chosen:** a modal window over the page, about 720 px wide, with one row per action. **Rejected:** confirming inside the 358 px panel. A row needs a title, up to six chips and a reason; in the panel each would wrap to four lines, and the person would confirm a list they cannot take in at a glance. A decision that changes things deserves the whole attention, which is what a modal window is for.

```
+-- Confirm 5 actions ------------------------------------------------------- [x] --+
| This is exactly what will be done, in this order. Uncheck what you do not want.   |
|                                                                                   |
| Create in  [ Website relaunch  v ]                                                |
| (i) The 14 members of Website relaunch will be able to read these work items.     |
|-----------------------------------------------------------------------------------|
| [-] Select all                                                    4 of 5 selected |
|-----------------------------------------------------------------------------------|
| [x] 1  Create a work item                                    From sticky 1 [Edit] |
|        Call the print shop about the late boxes                                   |
|        (>) In progress   [ No priority ]  [ No assignee ]  [ No due date ]        |
| [x] 2  Create a work item                                    From sticky 2 [Edit] |
|        Collect banner sizes for the fair                                          |
|        (>) In progress   [ No priority ]  [ Lina Mansour ]  [ No due date ]       |
| [ ] 3  Create a work item                                    From sticky 3 [Edit] |
|        Book the van for Thursday                                                  |
|        ( ) Todo          [ No priority ]  [ No assignee ]  [ 24 Dec 2026 ]        |
| [x] 4  Create a work item                                    From sticky 4 [Edit] |
|        Send the price list to Omar                                                |
|        (v) Done                                                                   |
| [x] 5  Create a work item                                    From sticky 5 [Edit] |
|        Renew the domain                                                           |
|        (v) Done                                                                   |
|-----------------------------------------------------------------------------------|
| Your stickies stay as they are.                    [ Cancel ]  [ Confirm 4 actions ]|
+-----------------------------------------------------------------------------------+
```

- **Header.** The title counts the actions. One sentence says that this is exactly what will be done.
- **Create in.** Shown when the plan creates something. Plane's project dropdown, with "Personal tasks" as its first entry. It sets every new task at once. Under it, the consequence before the action (`voice.md`): for a project, how many members will read; for personal tasks, "Only you can see them."
- **Select all.** One `Checkbox` above the list. All checked: a check. None: empty. Some: the half sign, with `aria-checked="mixed"`. Pressing it in the half state checks all; pressing again unchecks all. Beside it "4 of 5 selected", a live region.
- **A row** is a checkbox, the number, the verb as a fixed phrase ("Create a work item", "Change WEB-12", "Add a comment to WEB-12", "Create a personal task", "Complete the personal task", "Move the personal task into Website relaunch", "Write a request: New device", "Send the request"), then the title, then Plane's own property chips. A change shows the old value struck through before the new one: "~~Todo~~ Done". "From sticky 1" names the source and shows its text in a tooltip.
- **Edit** opens the row in place: the title becomes a field and every chip becomes Plane's own dropdown for that property, with the row's own project dropdown first (FR-34.13). Changing the project resets a status or person that does not exist there and marks them. "Done" closes the row. Nothing is asked of the server while editing; the server checks every value at Confirm.
- **Marks.** A value the assistant could not match is empty, its chip has a warning border, and a sentence under the row says why: "Nobody called "sam" in this project.", "Two people are called "sam". Choose one.", "Personal tasks have no status "In progress". Choose a project to keep it.", "This name stands only in the text of a work item, so it was not used."
- **A row that cannot run** has a disabled checkbox and its reason in text: "You can read Website relaunch but not add work items to it." It does not count toward "Select all".
- **A row that needs a value** (a project, a title) cannot be checked until it has one. The footer says "2 actions need a value from you.", and Confirm moves focus to the first.
- **A request** is two rows. "Write a request: New device" shows every answer under it, open, then the approval steps and "Who will be able to read this" from the New work item window (8.2). "Send the request" is its own row, unchecked at first, with its consequence: "Step 1 of 2: Mona Aziz is asked to approve. Sending cannot be taken back." With answers missing it is disabled: "2 required answers are missing. The request stays a draft."
- **Rows that depend on another** are indented under it. Unchecking the upper row unchecks them, and a line says so.
- **Footer.** A standing line for what stays ("Your stickies stay as they are."), "Cancel", and the primary button, which counts: "Confirm 4 actions". With nothing checked it is disabled and reads "Check at least one action."

| State of the window           | What it shows                                                                                                                                                                                                                                                                                                  |
| ----------------------------- | -------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| Reviewing                     | As drawn. Focus starts on "Select all"                                                                                                                                                                                                                                                                         |
| Editing a row                 | That row open; the others unchanged                                                                                                                                                                                                                                                                            |
| Running                       | Rows are read-only. Each gets a spinner in place of its checkbox as its turn comes. The button reads "Doing 2 of 4." and is disabled, so a second press does nothing; the server would also run it once (FR-34.15). The window cannot be closed by Escape while it runs; closing the tab does not stop the run |
| Done, all                     | Title "4 done". Each row: a check mark, "Done.", the code as a link (`ItemCode`), "Open". Unchecked rows are greyed with "Not checked." Footer: "Your stickies are still there." with "Open Stickies", and "Close"                                                                                             |
| Done, with failures           | Title "3 done, 1 not done". The failed row has a danger icon and its reason: "Not done. You can read Website relaunch but not add work items to it." It keeps its checkbox, so it can be corrected and confirmed again. Footer: "Close" and "Confirm 1 action"                                                 |
| Changed meanwhile             | The row has a warning icon: "Not changed. The status is now Cancelled; it was Todo when the plan was made." and a box "Change it anyway" for a second Confirm (FR-34.16)                                                                                                                                       |
| Waits for a failed row        | "Not done. The work item above it was not created."                                                                                                                                                                                                                                                            |
| Connection lost while running | "The connection was lost. The actions go on. Reading the results…", then the results from the server                                                                                                                                                                                                           |
| Plan too old                  | Nothing ran: "This plan is more than 30 minutes old. Ask again." and "Close"                                                                                                                                                                                                                                   |
| AI switched off meanwhile     | "AI help was switched off. Nothing was done."                                                                                                                                                                                                                                                                  |

_As built (TK-225)._ The window is `orgdesk/assistant/plan-window.tsx`, a row is `plan-row.tsx`, "Create in" is `place-select.tsx`, and what the window checks, changes and sends is `confirm.ts` with its tests. It sends `POST /api/od/assistant/run/` (design.md 11.13, built by TK-224) and reads `GET …/assistant/runs/latest/` when the connection is lost. Where it differs from the table above:

- The run is one request, so the window cannot know whose turn it is. Every checked row shows a spinner together, and the button reads "Doing 4 actions." instead of "Doing 2 of 4.".
- Propel's widths are 576, 672 and 800 px; the window is 672 px. On a phone it is propel's full size, with the buttons stretched.
- A change shows no struck-through old value, and a request is not two rows: the server registers only "Create a work item" and "Create a personal task" so far. The verbs for the other kinds are in the catalogue.
- "Confirm" does not move focus to a row that needs a value. Such a row cannot be checked, its sentence says what it needs, and the footer counts these rows.
- A field the window cleared when the project changed keeps its warning mark until the person sets it, even when some people stayed.
- Moving a task to personal tasks keeps its status, so the server can still take "Done" from it.

**The owner's example**, as the mockup shows it: five stickies; the sentence "take all my stickies and organize it as organized tasks for example, and put the first two as on progress. and complete the last two"; five rows, the first two In progress, the third in the project's default status, the last two Done; the third unchecked gives "Confirm 4 actions" and the half sign on "Select all" (FR-34.18).

**Phone** (under 768 px).

- The button is 44 px, 16 px from the edges plus the bottom safe-area inset. It is hidden while a text field has focus and while a window or sheet is open.
- The panel is a full-screen sheet. Its field has 16 px text and sits above the keyboard.
- The confirmation window is full screen and one column: the checkbox and the verb on the first line, the title under it, the chips wrapping under the title. "Select all" and the footer stay in place while the rows scroll. Buttons are 44 px high and "Confirm" has the full width.
- The 8 px gap of section 11 holds between rows' checkboxes: each row is at least 44 px high.

**Arabic.** Everything mirrors: the button is at the bottom left, the panel at the left edge, the person's sentence at the left and the answer at the right, checkboxes at the right. The send icon mirrors; the AI star, the check and the progress ring do not (2.7). Codes such as WEB-31 stay left to right through `ItemCode`. Titles are what a person or the model wrote, so they use `dir="auto"`. The old and the new value of a change keep their order in reading direction: old first. An answer in English inside an Arabic panel keeps its own direction.

**Dark.** Only propel's tokens are used, so both themes and the brand colour apply (section 1, rule 5). The warning border of a mark is `--border-warning-strong`; the half sign and the check use the accent fill of 2.2. In the dark theme a failed row uses the danger text colour and an icon, never a filled danger background (2.1).

**Keyboard.**

- O then A opens the panel and puts focus in the field. The same keys close it. Escape closes the panel and returns focus to where it was; the conversation stays.
- The command menu has "Ask the assistant" in its general group, and for typed text a last row "Ask the assistant: …" that opens the panel and sends it.
- In the panel, Tab order is: the field, Send or Stop, then the conversation from the newest part, then the header buttons. "Review and confirm" gets focus when a plan becomes ready and the panel is open.
- In the window: Tab moves through "Create in", "Select all", then each row (checkbox, Edit), then the footer. Space toggles a checkbox. Up and Down arrows move between row checkboxes. Enter on a row opens Edit; Escape closes Edit first, then the window. The window traps focus and returns it to "Review and confirm".
- No key confirms a plan by itself: Confirm is pressed with focus on it (12.2, "There is no single-key shortcut for a decision").

**Screen reader.**

- The panel is a `complementary` landmark named "Assistant". The conversation is a `log` that is polite: a new answer is announced once it is complete, an arriving plan as "Action 3 of the plan has arrived", never every word and never every second.
- The window is a `dialog` named by its title and described by its first sentence. The rows are a list; each checkbox is named by the whole action: "Action 1: create a work item, Call the print shop about the late boxes, status In progress, from sticky 1."
- A mark is tied to its chip with `aria-describedby`. A disabled row says its reason in its name.
- While running, a live region says "Doing 2 of 4", and at the end "3 done, 1 not done", then focus moves to the first row that was not done, or to Close.
- The button's ring and dots have text equivalents (the table above). Motion stops under `prefers-reduced-motion`: the ring becomes a still mark with the same name.

**Texts.** Written for both languages from the meaning (`voice.md`). The Arabic has not been read by a native reviewer (FR-07.6).

| Where                   | English                                                                                                                | Arabic                                                                                                         |
| ----------------------- | ---------------------------------------------------------------------------------------------------------------------- | -------------------------------------------------------------------------------------------------------------- |
| Button, panel title     | Assistant                                                                                                              | المساعد                                                                                                        |
| Under the title         | Answers come from {organization}'s AI server. Nothing is changed until you confirm.                                    | الإجابات من خادم الذكاء الاصطناعي لدى {organization}، ولا يتغير شيء قبل تأكيدك.                                |
| Empty panel             | Say what you need. For example:                                                                                        | يمكنك كتابة ما تحتاج إليه، مثلًا:                                                                              |
| Example                 | Turn my stickies into tasks                                                                                            | تحويل ملاحظاتي اللاصقة إلى مهام                                                                                |
| Example                 | What is overdue for me?                                                                                                | ما المتأخر من مهامي؟                                                                                           |
| Example                 | How do I send a request?                                                                                               | كيف أرسل طلبًا؟                                                                                                |
| Example, on a work item | Summarize this work item                                                                                               | تلخيص عنصر العمل هذا                                                                                           |
| Example, on a list      | Change these work items                                                                                                | تعديل عناصر العمل هذه                                                                                          |
| Field                   | An instruction or a question                                                                                           | تعليمات أو سؤال                                                                                                |
| Buttons                 | Send · Stop · New conversation · Close                                                                                 | إرسال · إيقاف · محادثة جديدة · إغلاق                                                                           |
| Under the field         | This conversation is kept in this tab only. It is gone when you reload or sign out.                                    | تبقى هذه المحادثة في هذا التبويب فقط، وتزول عند إعادة التحميل أو تسجيل الخروج.                                 |
| Kind                    | Taken as an instruction.                                                                                               | فُهمت على أنها تعليمات.                                                                                        |
| Kind                    | Taken as a question about how to do something.                                                                         | فُهمت على أنها سؤال عن طريقة القيام بشيء.                                                                      |
| Kind                    | Taken as a question about work.                                                                                        | فُهمت على أنها سؤال عن العمل.                                                                                  |
| The other kinds         | Search the help instead · Find work items instead · Make a plan instead                                                | البحث في المساعدة بدلًا من ذلك · البحث في عناصر العمل بدلًا من ذلك · إعداد خطة بدلًا من ذلك                    |
| What was read           | Read: {used} of your {of} stickies.                                                                                    | قُرئ {used} من {of} من ملاحظاتك اللاصقة.                                                                       |
| Not all read            | Ask again for the others.                                                                                              | يمكنك السؤال مجددًا عن الباقي.                                                                                 |
| People ahead            | 2 people are ahead of you.                                                                                             | أمامك شخصان.                                                                                                   |
| Arriving                | The plan is being written. Action {n} has arrived. {seconds} seconds so far.                                           | الخطة قيد الكتابة. وصل الإجراء {n}. مضت {seconds} ثانية.                                                       |
| Slow server             | A plan takes about {minutes} minutes on this server.                                                                   | تستغرق الخطة نحو {minutes} دقائق على هذا الخادم.                                                               |
| Go on working           | You can close this panel and go on working. You are told when the plan is ready.                                       | يمكنك إغلاق هذه اللوحة ومتابعة عملك، وسيصلك تنبيه عند جاهزية الخطة.                                            |
| Plan ready              | {count} actions proposed. Nothing is done until you confirm.                                                           | {count} إجراءات مقترحة. لا يُنفَّذ شيء قبل تأكيدك.                                                             |
| Toast                   | Your plan is ready: {count} actions. Nothing is done until you confirm.                                                | خطتك جاهزة: {count} إجراءات. لا يُنفَّذ شيء قبل تأكيدك.                                                        |
| Button                  | Review and confirm                                                                                                     | مراجعة وتأكيد                                                                                                  |
| Stopped                 | You stopped it after {seconds} seconds. {count} actions were ready.                                                    | أُوقفت بعد {seconds} ثانية. كانت {count} إجراءات جاهزة.                                                        |
| Cut short               | The answer was cut short after 10 minutes. {count} actions are ready.                                                  | انقطعت الإجابة بعد 10 دقائق. {count} إجراءات جاهزة.                                                            |
| Dropped                 | {count} proposals were left out because they could not be checked.                                                     | استُبعدت {count} مقترحات لتعذّر التحقق منها.                                                                   |
| Nothing found           | Nothing that fits was found among the things you can open.                                                             | لم يُعثر على ما يطابق ذلك بين ما هو متاح لك.                                                                   |
| Not found               | {ref} does not exist, or you do not have access to it.                                                                 | العنصر {ref} غير موجود، أو ليس متاحًا لك.                                                                      |
| Does not delete         | The assistant does not delete. You can delete a sticky yourself on the Stickies page.                                  | المساعد لا يحذف. يمكنك حذف الملاحظة اللاصقة من صفحة الملاحظات اللاصقة.                                         |
| Does not decide         | The assistant does not approve, reject or send back. Open the request and decide there.                                | المساعد لا يتخذ قرار الموافقة أو الرفض أو الإعادة للتعديل. يمكنك فتح الطلب واتخاذ القرار هناك.                 |
| No other project        | A work item cannot change its project in this app. Its status, cycle, module and parent can change.                    | لا يمكن نقل عنصر العمل إلى مشروع آخر في هذا التطبيق، ويمكن تغيير حالته ودورته ووحدته وعنصره الأصل.             |
| Help                    | From the help:                                                                                                         | من المساعدة:                                                                                                   |
| Help link               | Open {page}                                                                                                            | فتح {page}                                                                                                     |
| Help, slow server       | Write a short answer                                                                                                   | كتابة إجابة قصيرة                                                                                              |
| No help text            | No help text fits this question. {support} can help.                                                                   | لا يوجد نص مساعدة يناسب هذا السؤال. يمكنك التواصل مع {support}.                                                |
| Window title            | Confirm {count} actions                                                                                                | تأكيد {count} إجراءات                                                                                          |
| Window, first line      | This is exactly what will be done, in this order. Uncheck what you do not want.                                        | هذا ما سيُنفَّذ بالضبط وبهذا الترتيب. يمكنك إلغاء تحديد ما لا تريده.                                           |
| Place                   | Create in                                                                                                              | الإنشاء في                                                                                                     |
| Readers                 | The {count} members of {project} will be able to read these work items.                                                | سيتمكن أعضاء مشروع «{project}»، وعددهم {count}، من قراءة عناصر العمل هذه.                                      |
| Personal                | Personal tasks. Only you can see them.                                                                                 | المهام الشخصية. لا يراها أحد سواك.                                                                             |
| Select all              | Select all                                                                                                             | تحديد الكل                                                                                                     |
| Count                   | {checked} of {count} selected                                                                                          | {checked} من {count} محددة                                                                                     |
| Verb                    | Create a work item                                                                                                     | إنشاء عنصر عمل                                                                                                 |
| Verb                    | Change {ref}                                                                                                           | تعديل {ref}                                                                                                    |
| Verb                    | Add a comment to {ref}                                                                                                 | إضافة تعليق إلى {ref}                                                                                          |
| Verb                    | Create a personal task                                                                                                 | إنشاء مهمة شخصية                                                                                               |
| Verb                    | Complete the personal task                                                                                             | إكمال المهمة الشخصية                                                                                           |
| Verb                    | Move the personal task into {project}                                                                                  | نقل المهمة الشخصية إلى «{project}»                                                                             |
| Verb                    | Write a request: {type}                                                                                                | كتابة طلب: {type}                                                                                              |
| Verb                    | Send the request                                                                                                       | إرسال الطلب                                                                                                    |
| Source                  | From sticky {n}                                                                                                        | من الملاحظة اللاصقة {n}                                                                                        |
| Row button              | Edit · Done                                                                                                            | تعديل · تم                                                                                                     |
| Mark                    | Two people are called "{word}". Choose one.                                                                            | هناك شخصان باسم «{word}». يلزم اختيار أحدهما.                                                                  |
| Mark                    | Personal tasks have no status "{status}". Choose a project to keep it.                                                 | المهام الشخصية ليست لها حالة «{status}». اختيار مشروع يُبقي هذه الحالة.                                        |
| Mark                    | This name stands only in the text of a work item, so it was not used.                                                  | ورد هذا الاسم في نص عنصر عمل فقط، ولذلك لم يُستخدم.                                                            |
| Cannot run              | You can read {project} but not add work items to it.                                                                   | يمكنك قراءة مشروع «{project}» دون إضافة عناصر عمل إليه.                                                        |
| Send, consequence       | Step 1 of {steps}: {name} is asked to approve. Sending cannot be taken back.                                           | الخطوة 1 من {steps}: يُطلب القرار من {name}. لا يمكن التراجع عن الإرسال.                                       |
| Send, not possible      | {count} required answers are missing. The request stays a draft.                                                       | تنقص {count} إجابات مطلوبة، ويبقى الطلب مسودة.                                                                 |
| Footer                  | Your stickies stay as they are.                                                                                        | تبقى ملاحظاتك اللاصقة كما هي.                                                                                  |
| Footer                  | {count} actions need a value from you.                                                                                 | {count} إجراءات تحتاج إلى قيمة منك.                                                                            |
| Confirm                 | Confirm {count} actions                                                                                                | تأكيد {count} إجراءات                                                                                          |
| Nothing checked         | Check at least one action.                                                                                             | يلزم تحديد إجراء واحد على الأقل.                                                                               |
| Running                 | Doing {n} of {count}.                                                                                                  | جارٍ تنفيذ {n} من {count}.                                                                                     |
| Result title            | {done} done, {failed} not done                                                                                         | نُفِّذ {done}، وتعذّر تنفيذ {failed}                                                                           |
| Result                  | Done.                                                                                                                  | تم التنفيذ.                                                                                                    |
| Result                  | Not checked.                                                                                                           | غير محدد.                                                                                                      |
| Changed meanwhile       | Not changed. The status is now {now}; it was {before} when the plan was made.                                          | لم يتغير. الحالة الآن «{now}»، وكانت «{before}» عند إعداد الخطة.                                               |
| Changed meanwhile, box  | Change it anyway                                                                                                       | التغيير على أي حال                                                                                             |
| Waits for a failed row  | Not done. The work item above it was not created.                                                                      | لم يُنفَّذ، لأن عنصر العمل الذي فوقه لم يُنشأ.                                                                 |
| After the run           | Your stickies are still there.                                                                                         | ما زالت ملاحظاتك اللاصقة في مكانها.                                                                            |
| Connection lost         | The connection was lost. The actions go on. Reading the results…                                                       | انقطع الاتصال، والإجراءات مستمرة. جارٍ قراءة النتائج…                                                          |
| Plan too old            | This plan is more than 30 minutes old. Ask again.                                                                      | مضى على هذه الخطة أكثر من 30 دقيقة. يلزم طلبها من جديد.                                                        |
| AI switched off         | AI help was switched off. Nothing was done.                                                                            | أُوقفت مساعدة الذكاء الاصطناعي. لم يُنفَّذ شيء.                                                                |
| Last run                | Your last plan ran at {time}: {done} done, {failed} not done.                                                          | نُفِّذت خطتك الأخيرة عند {time}: نُفِّذ {done} وتعذّر {failed}.                                                |
| Settings, after a test  | A plan of five actions takes about {n} seconds on this server.                                                         | تستغرق خطة من خمسة إجراءات نحو {n} ثانية على هذا الخادم.                                                       |
| Settings, slow          | A plan of five actions takes about {n} minutes on this server. People can go on working and are told when it is ready. | تستغرق خطة من خمسة إجراءات نحو {n} دقائق على هذا الخادم. يستطيع الجميع متابعة العمل ويصلهم تنبيه عند جاهزيتها. |
| Settings, reading       | The model reads {tokens} tokens at once: about 20 short lines.                                                         | يقرأ النموذج {tokens} رمزًا في المرة الواحدة: نحو 20 سطرًا قصيرًا.                                             |
| Settings, people        | It serves {count} people at the same time. The others wait in line.                                                    | يخدم {count} أشخاص في الوقت نفسه، وينتظر الآخرون دورهم.                                                        |

Counted nouns in Arabic take their form from the plural rules of the string files, as everywhere (`voice.md`): «إجراء واحد», «إجراءان», «3 إجراءات», «11 إجراءً».

**Rejected wording, for `voice.md`.** "Thinking…", "Working on it…" and "I will create 5 tasks": the first two hide what the server is doing, and the product has no "I". "Apply" and "Execute" on the button: they name the mechanism. Chosen: "Confirm 4 actions", then "4 done".

**Review against the UX laws** (section 13.2 does the same for the five most used screens).

| Law              | Where it holds                                                                                                                                         | Where it strains                                                                     |
| ---------------- | ------------------------------------------------------------------------------------------------------------------------------------------------------ | ------------------------------------------------------------------------------------ |
| Fitts            | The button is 40 px in a corner, 44 px on a phone. Confirm is the last and largest control of the window                                               | The corner is far from the title of a work item. The keys O then A are the short way |
| Hick             | The panel has one field. The window has one primary button                                                                                             | A plan of 50 rows is long. "Select all" and the count keep it one decision           |
| Jakob            | A round button in the bottom corner that opens a conversation is what people know from other products. The window is Plane's dialog with Plane's chips | Toasts move 56 px. Nothing else of Plane moves                                       |
| Miller           | Rows are grouped under what they depend on. The panel shows a plan as a short numbered list                                                            |                                                                                      |
| Doherty          | The sentence appears at once, the kind line and "Read: …" within a second, a help text at once. The server's minutes are counted in seconds on screen  | A plan cannot be faster than the server                                              |
| Error prevention | Nothing happens before Confirm. "Send the request" starts unchecked. A changed value is not replaced. Each consequence stands before the action        |                                                                                      |

**Read with this section.** Section 1, the table "Where the design is ours": its row "AI proposals" is the assistant's panel and window. 6.2: `AiProposalList` is replaced by the three parts above. 8.8: the command menu's group "Ask AI" is the one command "Ask the assistant". 9.1: the test result gains the four "Settings" sentences of the table above. 9.3: its entry table and proposal list are replaced by this section; its filter answer, its moments and "What the assistant never offers" are kept, with one change: sending a request is offered, as its own unchecked row. Section 11: "AI. The popover becomes a bottom sheet" holds for writing help; the assistant follows "Phone" above. 13.1: FR-34 lives here.

**Not verified.** The pictures in `mockups/assistant.html` are drawn by hand in Plane's look; they are not the running app, and no code exists yet. That propel's `Drawer` stays open while the page behind it is used, and how the toast container is named in a style rule, were read in propel's types and compiled classes, not tried in the app. The 56 px by which toasts rise is the button's 40 px plus 16 px.

## 10. What does not integrate cleanly, and what the system design must give

These are the places where "use Plane's page" needs more than markup. Each says what the interface needs. `design.md` decides how.

1. **Plane's list, board, table and peek view read from Plane's stores.** They are keyed by project and expect that project's members, states and labels to be loaded (review finding M12). `design.md` closes queue projects to Plane's own endpoints. So a queue, and the request tabs of Your work, need a store adapter fed by our endpoints that gives Plane's row shape, the group values, and the rule for who can be assigned. Without it the queue would be a look-alike list, which is the redundancy NFR-15 forbids. The same adapter serves the peek view and the item page for a request.
2. **Routes.** A queue needs its own addresses, and `mergeRoutes` matches by file, not by address (`apps/web/app/routes/helper.ts:15-76`, review finding M13). The design asks for addresses of the same shape as a project's, mounting Plane's layout components.
3. **The admin console has its own sign-in.** Email, Authentication and AI are Plane's pages in the console, and `design.md` keeps the console for one emergency account. Org admins need those three forms. Either org admins with the right permission may open those console pages, or the same form components are mounted in workspace settings and the console pages are removed. The interface is the same form either way, and there must be only one of each. `design.md` version 1.2 puts AI in a workspace settings tab; this design follows whichever is chosen and asks only that the old console page does not stay beside it.
4. **Plane pages whose endpoints are turned off.** Workspace members, project members, exports, webhooks and API tokens still have pages (review finding M13). Each must be replaced in place or leave the menu. Section 5.4 says which.
5. **The inbox lists only work item notices.** Request and approval notices must arrive through the same list and count, or a second inbox appears.
6. **Home widgets are a fixed list** with keys stored per person (`C/home/home-dashboard-widgets.tsx:22`). Three new keys must be accepted by the server.
7. **Your work tabs are constants** (`packages/constants/src/profile.ts`) and the page also serves other people. The tabs need per-person visibility and counts from one small endpoint.
8. **Drafts.** Plane's drafts are work items in a project. Request drafts are ours. The Drafts page needs both in one list.
9. **Intake stays, and it resembles requests.** It is a project's suggestion box, off by default. Two inboxes for "things people ask for" can confuse. Removing Intake would cut a working Plane feature and make merges harder. The design keeps it off by default and words its settings text to point to request types. If the owner prefers, hiding it is one constant.
10. **Arabic.** Plane has no Arabic language file and no right-to-left mode. With the page direction set, most of the layout mirrors. Found so far that does not: the peek view is fixed to the right edge (`C/issues/peek-overview/view.tsx:133`), the item page's panel border (`:289`), the search field's icon in the top bar, and the active tab mark, which is positioned from the left. A full pass of every page is needed in M1.
11. **Hard-coded English.** Many Plane components carry English text outside the language files (review finding M14), including the old AI popover. Every page in section 5 needs its strings moved before Arabic can be complete.
12. **Streaming.** The AI screens need an endpoint that streams, reports the place in line, stops when the browser disconnects, and can finish a proposal run after the window closes and raise a notice.

## 11. Responsive rules and the phone

Plane's own responsive behaviour is kept. Nothing replaces its navigation on a phone. The pictures are in the mockup, section 12.

| Width            | What Plane does                                                                                                                                                                                  | What the additions do                                                |
| ---------------- | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------ | -------------------------------------------------------------------- |
| 1000 px and more | Sidebar, main area, side panels                                                                                                                                                                  | The route runs across. The peek view takes half the main area.       |
| 768 to 999 px    | The sidebar overlays the page (`C/sidebar/resizable-sidebar.tsx:214`). Side panels move under the main column.                                                                                   | The route runs downward. Dashboard cards are half or full width.     |
| Under 768 px     | Tab strips become a menu. List rows wrap their chips under the title. The peek view is full width. The sidebar keeps its last state: if it was left open it takes two thirds of a 390 px screen. | Below. The design asks that the sidebar starts closed at this width. |

- **Your work.** Plane's tab menu lists the new tabs with their counts. Summary puts "Waiting for you" first.
- **Lists.** Rows are Plane's wrapped rows: code and title, then chips. No table is squeezed.
- **Deciding.** The peek view is the full screen. The DecisionBar stacks: the sentence, then three buttons of equal width, 44 px high. Reject and Send back open the reason field above the buttons.
- **New request.** The window is full screen in one column. The route and the readers are collapsed rows above the footer. File questions offer the camera and the phone's files.
- **Targets and text.** Every control added by this design is 44 px high on a phone with 8 px between neighbours. Inputs use 16 px text so the page does not zoom.
- **AI.** The popover becomes a bottom sheet. The proposal list is one column; chips wrap under each title.
- **Read-only on phones.** The types and forms builder, dashboard editing, the formula editor and timeline editing need 768 px. Below that they show their content read-only with one line saying so. NFR-10 asks that sending a request works on a phone; deciding and reading also do.
- **Safe areas.** The DecisionBar and window footers add the bottom safe-area inset and never cover a focused field.
- The page never scrolls sideways. A wide table scrolls inside its own frame.

**Dropped from version 1.0:** the bottom tab bar. It was a second navigation.

## 12. Interaction states, keyboard and accessibility

### 12.1 States

| Element                             | Default                                                  | Hover                               | Focus (keyboard)                     | Pressed             | Disabled                                                             | Loading                                             | Error                                                                                      |
| ----------------------------------- | -------------------------------------------------------- | ----------------------------------- | ------------------------------------ | ------------------- | -------------------------------------------------------------------- | --------------------------------------------------- | ------------------------------------------------------------------------------------------ |
| Primary button                      | Accent fill, white text                                  | Hover fill                          | 2 px accent-text ring, 2 px offset   | Pressed fill        | `bg-layer-disabled`, disabled text, reason in a tooltip or beside it | Spinner replaces the icon, label stays, width fixed | n/a                                                                                        |
| Secondary and danger-outline button | Control border                                           | `bg-layer-1-hover` or danger-subtle | Same ring                            | One step darker     | Same                                                                 | Same                                                | n/a                                                                                        |
| Field                               | Control border                                           | Border one step darker              | Ring; the border becomes accent text | n/a                 | Subtle fill, no ring                                                 | n/a                                                 | Danger border, an alert icon and the message under the field, tied with `aria-describedby` |
| Row or card that opens              | Surface                                                  | `bg-layer-1`                        | Ring inside the row                  | `bg-layer-1-active` | n/a                                                                  | Skeleton                                            | n/a                                                                                        |
| Selected row                        | Accent-subtle fill, accent-subtle border, `aria-current` | n/a                                 | Ring                                 | n/a                 | n/a                                                                  | n/a                                                 | n/a                                                                                        |
| Badge                               | Static; not interactive                                  | n/a                                 | n/a                                  | n/a                 | n/a                                                                  | n/a                                                 | n/a                                                                                        |

Feedback rules: a press shows its state within 100 ms; an action that takes more than 1 second shows a spinner in the control; lists and pages use skeletons, never a blank area; a success that is visible on screen gets no toast; a toast is used when the changed thing leaves the screen (an approved request, a taken request). Toasts are announced through a polite live region and stay 6 seconds.

### 12.2 Keyboard

- Tab order follows reading order: skip link, sidebar, top bar, page title, page content, sticky bar. In Arabic the same order runs from the right.
- **Home, New request widget:** the search field has focus on arrival on desktop. Down arrow moves into the results; Enter opens a type.
- **Request form:** fields in order, then Send request, then Save draft. After a failed send, focus moves to the error summary.
- **Request detail:** title, status, route (one stop per Tab, each read with its state), answers, conversation, comment box, actions.
- **Your work, Approvals:** Up and Down arrows move through the list and Enter opens the request in the peek view; Tab moves into the peek view and reaches the comment and the three buttons in visual order. After a decision, focus goes to the next request in the list. Send back and Reject move focus into the reason field; Escape returns to the three buttons. There is no single-key shortcut for a decision.
- **Queue:** arrow keys move between rows, Enter opens, T takes the focused request. Single-letter shortcuts follow Plane's existing shortcut setting and can be turned off.
- **Dialogs and drawers** trap focus, close on Escape and return focus to what opened them. Destructive dialogs put focus on Cancel.
- **Comboboxes, menus, tabs and segmented controls** follow the WAI-ARIA patterns as propel's Base UI parts implement them, with arrow keys reversed in right-to-left.
- **Dragging** always has a second way: sortable lists have "Move up" and "Move down" in the row menu; dashboard cards and Gantt bars have menu commands.

### 12.3 Accessibility checks for every new screen (NFR-11, WCAG 2.2 AA)

1. Text contrast at least 4.5 to 1, large text and control boundaries at least 3 to 1, in both themes, checked from tokens (section 2).
2. Nothing is told by colour alone: statuses, time targets, health, chart series, required fields and errors all carry text or shape.
3. Every control has a name; icon buttons have a label; images of logos have the organization's name as alt text.
4. Focus is always visible and never hidden under a sticky bar (2.4.11).
5. Targets are at least 24 by 24 px everywhere (2.5.8) and 44 px on phones.
6. Every drag has a non-drag way (2.5.7).
7. Pages reflow at 320 px without sideways scrolling, and survive text spacing overrides and 200% zoom.
8. Motion stops under `prefers-reduced-motion`.
9. Forms: real labels, errors in text beside the field, a summary after a failed send, nothing asked twice (resubmitting a sent-back request keeps every answer, 3.3.7).
10. The support contact from Branding is in the same place on every page that offers help: the bottom of the sidebar and the sign-in page (3.2.6).
11. Sign-in needs no memory test: it is single sign-on (3.3.8).
12. Language is set on `<html>`, and on any text in the other language.
13. Each screen is tested with the keyboard alone, with one screen reader per platform, in Arabic and English, light and dark.

## 13. Coverage and review

### 13.1 Every feature and where it lives

| FR                                  | Plane page it extends, or the new page                                                                                                                                                      |
| ----------------------------------- | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| FR-01 Branding, no promotions       | Workspace settings, General (8.14); sign-in; help menu and About; section 7                                                                                                                 |
| FR-02 People, managers, invitations | Workspace settings, Members (8.22)                                                                                                                                                          |
| FR-03 Departments and teams         | New page Departments and teams, a team's page, the page behind an invite link (8.31); AudiencePicker (8.11)                                                                                 |
| FR-04 Roles and access              | The window People and roles of every place (8.26); new page Roles; Access tab on a person (8.12); Analytics Overview and emergency access (8.13); "Who can read this" (8.4); not-found page |
| FR-05 Sign-in                       | Sign-in page; admin console Authentication                                                                                                                                                  |
| FR-06 Audit log                     | New page Audit log (8.23)                                                                                                                                                                   |
| FR-07 Arabic and right-to-left      | Every page; rules in 2.5 and 2.7; section 10, points 10 and 11                                                                                                                              |
| FR-08 Custom fields                 | New page Custom fields (8.16); Plane's Properties panel, list columns and filters                                                                                                           |
| FR-09 Work item types and forms     | New page Work item types and forms (8.10); New work item window (8.2)                                                                                                                       |
| FR-10 Filters and saved views       | Plane's filter row and Views (8.18)                                                                                                                                                         |
| FR-11 Requests                      | "What do you need?" on the start page (8.1); the types in the sidebar's tree (3.1); New work item window (8.2); item page (8.4); Your work, Requests (8.3); Drafts (8.6)                    |
| FR-12 Approval chains               | Approval tab of the builder (8.10, 8.27); route in the item page (8.4); Your work, Approvals (8.3)                                                                                          |
| FR-13 Queue and lifecycle           | A department's Requests page (8.5)                                                                                                                                                          |
| FR-14 Notifications                 | Plane's inbox (8.7); Your work counts and the start page; profile Notifications                                                                                                             |
| FR-15 Time targets                  | Time targets tab of the builder; chips in the queue and Properties panel                                                                                                                    |
| FR-16 Stand-ins                     | Profile, Preferences; group and banner in Your work, Approvals                                                                                                                              |
| FR-17 Automation                    | Plane's Automations page, extended (8.23)                                                                                                                                                   |
| FR-18 Help links and ratings        | Builder tab; links in the New work item window; rating on the item page                                                                                                                     |
| FR-19 Formulas                      | Formula editor in the custom field editor (8.17)                                                                                                                                            |
| FR-20 Dashboards                    | New page Dashboards in the sidebar and a tab of a project and a list (8.29); the widget editor (8.19)                                                                                       |
| FR-21 Clients                       | New page Clients (8.23); project General                                                                                                                                                    |
| FR-22 Gantt                         | Plane's timeline layout (8.20)                                                                                                                                                              |
| FR-23 PDF reports                   | Report window from a project (8.21)                                                                                                                                                         |
| FR-24 Templates and recurring work  | New page Templates in the sidebar (8.25); "From template" in Plane's three New windows; "Save as template" in Plane's menus; the Properties panel; Automations; General settings            |
| FR-25 Time tracking                 | Item page; Your work, Time tab                                                                                                                                                              |
| FR-26 Workload                      | A ready-made dashboard and a widget (8.9, 8.29)                                                                                                                                             |
| FR-27 Budgets and health            | Projects page table layout; project General                                                                                                                                                 |
| FR-28 CSV                           | Workspace settings, Imports and exports                                                                                                                                                     |
| FR-29 Personal tasks and Your work  | Your work, the start page (8.1, 8.3); New work item window                                                                                                                                  |
| FR-30 Email relay                   | Admin console, Email (8.15)                                                                                                                                                                 |
| FR-31 Own AI server                 | Admin console, AI (9.1); Plane's AI popover and page editor menu (9.2)                                                                                                                      |
| FR-32, FR-34 The assistant          | A button on every page, its panel and the confirmation window; the command menu (9.4)                                                                                                       |
| FR-35 Floating stickies             | Plane's stickies, pinned over every page (8.32)                                                                                                                                             |
| FR-36 One tree of places            | The sidebar's tree (3.1); People and roles and Move (8.26)                                                                                                                                  |
| FR-37 Status sets and Blocked       | Settings, Statuses; a department's settings; Plane's States page (8.30)                                                                                                                     |
| FR-38 Work given to a team          | The row Team on an item; Your work, My teams (8.28)                                                                                                                                         |
| NFR-15 Extend, do not duplicate     | Sections 5 and 6                                                                                                                                                                            |

No feature is without a place. Parts with no interface of their own include FR-03.6, FR-08.4 and NFR-03, FR-19.5 and FR-19.7, FR-28.4 and FR-01.8.

### 13.2 UX-law review of the five most used screens

| Law                           | Home                                             | New work item window as a request                                 | Request in the item page                               | Your work, Approvals                                           | Department queue                           |
| ----------------------------- | ------------------------------------------------ | ----------------------------------------------------------------- | ------------------------------------------------------ | -------------------------------------------------------------- | ------------------------------------------ |
| Fitts: big and near           | The search field is the first and widest control | Send request is the main button at the end edge of a fixed footer | The DecisionBar stays at the bottom edge               | The whole row opens the request; Approve is the largest button | Take is in the row it acts on              |
| Hick: few choices             | One question; six types, the rest by search      | Only the questions that apply; two footer buttons                 | At most two actions per person                         | Three decisions, one of them the main one                      | Plane's five layouts, one default grouping |
| Jakob: follow conventions     | Plane's widgets                                  | Plane's window and chips                                          | Plane's item page                                      | Plane's list and peek view                                     | Plane's project list                       |
| Miller: chunk                 | Three widgets                                    | Questions, then route, then readers                               | Route, answers, conversation, properties               | Two groups: yours, and those you cover                         | Groups by status                           |
| Proximity and common region   | A row's buttons are in the row                   | Help sits under its field                                         | The route is one bordered panel                        | The decision bar is one region                                 | The time target sits beside the requester  |
| Doherty: answer within 400 ms | Filtering types is instant                       | "Sending…" at once; toast on success                              | A comment appears at once, marked "Sending"            | The next request opens at once                                 | Take updates the row at once               |
| Prevent errors                | No Approve on Home                               | "Who will read this" before sending; a double press sends once    | Reject and Send back need a reason and a named confirm | No decision buttons in rows                                    | A taken request cannot be taken twice      |

**Review against the frontend-design guidance.** The first plan of version 2.0 still had a "Requests" entry in the sidebar and status pills in our own colours. Both were cut: the entry repeated a tab, and the pills were the one element on the page that did not look like Plane. Statuses now use Plane's chip with a coloured icon and plain text. The approval route is the only shape Plane does not have, and it is drawn with Plane's accent, border and text variables only.

## 14. Conflicts found in the requirements

1. **FR-13.1 calls Changes requested an exit, and FR-12.8 lets the requester edit and send again.** The interface treats it as a waiting state that belongs to the requester (orange), not as an end. If it should be an end, the "Edit and send again" button has no place.
2. **A decision is final (A-08, FR-12.12), and approvers must decide quickly.** A one-press Approve cannot be undone. The design does not add a confirmation to Approve, because that would slow every decision to prevent a rare one; it separates the buttons and requires a typed reason for the two harsher decisions. An undo window of a few seconds would need FR-12.12 to allow a decision to be withdrawn before it is stored.
3. **FR-01.4 lets an admin keep a colour that is hard to read, and NFR-11 requires readable text.** Kept colours appear only on bands without small text; buttons and links always use the readable shade (section 2.2). The admin's exact colour therefore does not reach every element.
4. **NFR-11 covers new screens only, and Plane's own field borders and dark accent button do not meet it.** New screens use a stronger border and the corrected accent, so they look slightly firmer than untouched Plane screens. Raising Plane's own borders would mean changing Plane's files.
5. **FR-07.2 says to mirror the layout, and the FR-07 edge case keeps Gantt time left to right.** Charts are not mentioned. The design keeps every plotted time axis left to right (section 2.7 rule 10). This needs a test with Arabic readers before M5.
6. **FR-04.8 counts can identify a person in a small department.** A count of 1 under "HR, Leave, older than 7 days" tells an admin more than a number. The design adds no finer breakdown and no dates, but the requirement as written still allows this.
7. **FR-04.11 needs the admin to name the item, and the overview may not show titles or people.** An admin can only open what they know by number, from the audit log or from being told. This is intended, but it means "find the request of the manager who left" is not possible from the overview alone; the deactivation dialog (FR-02.6) is where those numbers are listed.
8. **FR-20.6 lets each card add filters.** Cards on one page can then count different things. The design marks such cards with a "Filtered" chip that states the difference.
9. **FR-22 labels a dependency on a task the viewer cannot open "Private task", and the glossary lists "private task" as a wrong name for a personal task.** A reader could take the bar for someone's personal task, which never appears on a Gantt. The design labels it "Task you cannot open". FR-22's wording should follow, or the glossary should allow the phrase.
10. **NFR-15 says to extend existing pages, and Plane's pages for email, sign-in methods and AI are in the admin console, which `design.md` reserves for one emergency account.** Section 10, point 3 gives the two ways out.
11. **FR-29.4 asks for the person's requests in Your work, and NFR-10 asks that a phone user can send a request quickly.** With no sidebar entry for requests, the path on a phone is Home, which is the landing page, or the New work item button. Both are one tap from anywhere once the sidebar is open. If testing shows people do not find it, the fix is the Home widget's place, not a new page.
12. **FR-32.11 names four places for the assistant, and FR-32.5 fills a request form.** A request form is in the New work item window, so 32.5 is reached from the Home widget and that window. It is listed in 9.3.

## 15. Where this differs from design.md

`design.md` version 1.2 is being revised for NFR-15 while this is written. These points need the two documents to agree.

1. **No "Requests" sidebar item.** `design.md` section 5 adds one new sidebar item with a catalogue. This design has none: the catalogue is the picker of the New work item window and the Home widget, the person's requests are a tab of Your work, and queues are under Departments (section 3.1).
2. **Request drafts appear in Plane's Drafts page.** `design.md` open question 7 says no. Section 8.6 and section 10, point 8.
3. **Where AI, email and sign-in settings live.** `design.md` 11.11 uses a tab in workspace settings. This design extends Plane's existing pages and asks for one place only (section 10, point 3).
4. **Applying the main colour.** `design.md` section 11.3 applies it with Plane's `applyCustomTheme`, which does not guarantee contrast. This document uses `applyBrand` (section 2.2).
5. **When the colour warning appears.** The exact test is the seed against the app background `#F2F2F3` (section 2.2).
6. **Arabic typeface.** IBM Plex Sans Arabic, with Noto Sans Arabic as the fallback (section 2.5).
7. **The Gantt placeholder label** is "Task you cannot open" (section 14, conflict 9).
8. **Patch register.** These files are touched by this design and should be in the register if they are not: `C/navigation/top-navigation-root.tsx`, `C/sidebar/sidebar-wrapper.tsx`, `C/workspace/sidebar/projects-list.tsx`, `C/workspace/sidebar/help-section/root.tsx`, `C/home/home-dashboard-widgets.tsx`, `W/(projects)/profile/[userId]/navbar.tsx`, `packages/constants/src/profile.ts`, `C/analytics/tabs.tsx`, `C/issues/peek-overview/view.tsx`, `C/issues/issue-modal/form.tsx`, `C/issues/issue-modal/components/project-select.tsx`, `C/issues/issue-detail/main-content.tsx`, `C/issues/issue-detail/sidebar.tsx`, `C/power-k/config/`, `apps/web/app/error/prod.tsx`, and the removals in section 7.

## 16. Not verified

- **The pictures are not the product.** The mockup changes live Plane pages in the browser. No code was changed, nothing is wired to data, and no hover, focus, keyboard or screen-reader behaviour was exercised.
- **The admin console.** This work had no sign-in for it. The AI page picture uses Plane's own screenshot as its frame. The Email and Authentication pages were read in source and in screenshots only.
- **Layouts of a queue other than the list.** Board, table, calendar and timeline were not captured with requests. Whether Plane's board and table accept rows from an adapter is the main technical risk (section 10, point 1).
- **Arabic.** The right-to-left pictures set the page direction on two pages. No other page was checked. IBM Plex Sans Arabic is not installed here; the pictures use Noto Sans Arabic. The Arabic text was written directly, not translated, and has not been read by a native reviewer (FR-07.6).
- **The page editor's AI menu and the item page's AI button** are hidden in the running app, because no AI server is set. The AI button in the pictures was placed where Plane's code renders it.
- **Streaming.** No real stream was run against the interface. Times in the pictures are examples.
- **Phone.** One width, 390 px, was captured. The New work item window, the AI popover and the builder pages were not captured at phone width.
- **The promotions list** in section 7 comes from a search of the source. Text that is built at run time, and pages behind feature switches, may hold more.
- **The count in section 5** depends on what is called a page. Dialogs and menus are counted only where they are listed.
- **Agreement with `design.md`.** It was read for the parts that touch the interface. Section 15 lists the differences found. Others may exist.
- **Carried over from version 1.0 and still open:** icon shapes in section 4 were taken from propel's export list and not all were seen; the CSS conversion for right-to-left in `design.md` (ADR-009) was not tested against `dir="ltr"` islands.
