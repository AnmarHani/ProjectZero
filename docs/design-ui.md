---
name: design-ui
description: Interface design for the internal project management and request platform built on Plane
project: ClickUp
type: design
status: proposed
version: 1.0
---

# Interface design

This document decides how the product looks, reads and behaves. It extends Plane's design system and adds only what the 30 features need. Architecture and data are in [design.md](design.md). The way the product sounds is in [voice.md](voice.md). A working picture of five screens is in [mockups/key-screens.html](mockups/key-screens.html).

Paths are relative to the repository root. `propel` means the published package `@makeplane/propel` 0.9.7, which `packages/tailwind-config/index.css:16` imports. Its token file is `node_modules/@makeplane/propel/dist/styles/variables.css`, cited below as `variables.css`. New web code goes in `apps/web/orgdesk/` and `apps/web/app/(orgdesk)/`, as `design.md` section 4 decides.

## 1. Design direction

The subject is office paperwork: a request leaves a desk, collects signatures in order, and comes back done. The one thing an employee wants to know is where their request is on that path. The design therefore has one signature element, the approval route, and keeps everything around it as quiet as Plane already is.

```
DESIGN SYSTEM — RECOMMENDED: "Routing slip"            target: internal work and request platform
  Pattern/layout : Plane's shell (rail, sidebar, main). Search-first portal, list-detail inbox for approvals.
                   why: one question on the first screen; a decision never needs a page change
  Style          : Minimal / Swiss, native to Plane     best for: dense work tools   perf/a11y: no new CSS framework, AA by token
  Colors         : primary: derived from the admin's colour (default seed #0B6B6B) · surface #FFFFFF / #141415
                   bg #F2F2F3 / #0F0F10 · text #0F0F10 / #E4E6E7
                   semantic: success #25743B · warning #973C00 · danger #A5261D (light values) · WCAG AA checked, section 2
  Typography     : Inter Variable (Latin) / IBM Plex Sans Arabic (Arabic)   scale: Plane's, Arabic one step larger
                   mood: plain, exact, unhurried
  Effects        : Plane's raised and overlay shadows · 150 to 250 ms · one orchestrated motion: the route draws itself once
  Avoid          : tile grids of categories · large brand-coloured areas · status by colour alone · centred hero · carousels
  Sections/pages : 1. Portal home  2. Request detail with route  3. My approvals  4. Department queue  5. Dashboards
```

```
DESIGN SYSTEM — ALTERNATIVE: "Service counter"         target: the same product, treated as a consumer help desk
  Pattern/layout : A separate full-width portal outside Plane's shell. Hero search over a bento grid of category tiles.
                   why: friendly first impression, large touch targets
  Style          : Soft cards, 16 px radius, illustrations   best for: public help centres   perf/a11y: extra images, second shell
  Colors         : primary: the admin's colour as a filled header band and tile accents · surface #FFFFFF · bg tinted with the brand
                   semantic: as recommended · AA depends on the chosen colour, because text sits on it
  Typography     : Readex Pro for headings (Latin and Arabic in one family) / Inter and IBM Plex Sans Arabic for body
  Effects        : soft shadows, tile hover lift, page transitions
  Avoid          : dense tables on portal pages
  Sections/pages : 1. Portal landing  2. Category page  3. Request wizard  4. "Track my request"  5. Staff area in Plane's shell
```

**Why the recommendation wins.**

1. Upstream merges stay cheap. The recommended direction uses propel's components and tokens unchanged and adds components in our own folder. The alternative needs a second shell, a second radius scale and a card kit that must be kept in step with Plane by hand.
2. The main colour is unknown until an admin picks it. The alternative puts text on large areas of that colour, so readability and taste both depend on a value we do not control. The recommended direction uses the colour only in small roles whose contrast is calculated (section 2.2).
3. It scales. Forty request types in a list stay scannable, mirror cleanly in Arabic and filter as you type. Forty tiles are a wall.
4. People with two roles are not sent between two products. An approver who also requests, or a resolver who also manages a project, stays in one shell.

**Where the design is ours.** Plane has no equivalent of six surfaces, and the character of the product is spent there. Everything else stays plain Plane.

| Surface | What makes it ours |
|---|---|
| Portal home | A question addressed to the person by name, one search field, and their own requests with the next move stated. No tiles. |
| Request detail | The approval route as the first thing under the title, with a status sentence that names who has it. |
| My approvals | One request at a time beside the list, the same route in small, and a decision bar that never scrolls away. |
| Dashboards | Fixed, validated chart colours that do not follow the brand, direct labels, and a plain note when totals cover only what the person can open. |
| Sign-in | A band in the organization's exact colour with its logo and name, beside one plain sign-in panel. The only large area of brand colour in the product. |
| PDF reports | The same band on the cover, the client's logo beside it, status and health shown as icon plus word exactly as on screen, and a timeline that repeats task names on every page. |

**What was changed after reviewing the first plan.** The first plan had a tile grid on the portal and a filled brand header. Both are what any service desk template ships. They were replaced by a question, a search field and a plain list, and the brand colour was reduced to small checked roles. Monospace item codes were dropped for Plane's own identifier style with tabular figures.

## 2. Tokens

All values are propel's unless marked new. Contrast ratios were calculated with the WCAG 2 formula from the token values converted from OKLCH to sRGB. They were not measured in a browser.

### 2.1 Neutral and semantic colour roles

| Role | Tailwind class | Token | Light | Dark | Lowest contrast, light / dark |
|---|---|---|---|---|---|
| App background | `bg-canvas` | `--bg-canvas` | `#F2F2F3` | `#0F0F10` | n/a |
| Page surface | `bg-surface-1` | `--bg-surface-1` | `#FFFFFF` | `#141415` | n/a |
| Card, group header | `bg-layer-1` | `--bg-layer-1` | `#F9F9F9` | `#181A1B` | n/a |
| Hover on a card | `bg-layer-1-hover` | `--bg-layer-1-hover` | `#F2F2F3` | `#1D1F20` | n/a |
| Main text | `text-primary` | `--txt-primary` | `#0F0F10` | `#E4E6E7` | 17.1 on canvas / 14.7 on surface |
| Secondary text | `text-secondary` | `--txt-secondary` | `#313435` | `#CACDCE` | 11.9 / 10.9 on layer-1 |
| Labels, metadata | `text-tertiary` | `--txt-tertiary` | `#494D50` | `#AFB3B6` | 7.6 / 7.8 on hover |
| Placeholder | `text-placeholder` | `--txt-placeholder` | `#5D6265` | `#959A9D` | 5.9 / 6.1 on layer-1 |
| Disabled text | `text-disabled` | `--txt-disabled` | `#767C7F` | `#7A8185` | 4.2 / 4.7 (disabled text is exempt) |
| Divider | `border-subtle` | `--border-subtle` | `#EAEBEC` | `#222425` | 1.2 (decoration only) |
| **Field and control border (new)** | `border-control` | `--border-control` = `--neutral-800` | `#767C7F` | `#7A8185` | 4.2 / 4.7 on surface |
| Success text | `text-success-primary` | `--txt-success-primary` | `#25743B` | `#6CD088` | 5.1 / 7.0 on its subtle background |
| Warning text | `text-warning-primary` | `--txt-warning-primary` | `#973C00` | `#FE9A00` | 6.4 / 6.5 on its subtle background |
| Danger text | `text-danger-primary` | `--txt-danger-primary` | `#A5261D` | `#EEA5A0` | 6.2 / 8.4 on its subtle background |
| Info text | `text-info-primary` | `--txt-info-primary` | `#1447E6` | `#8EC5FF` | 6.3 / 9.2 on its subtle background |
| Danger button | `bg-danger-primary` | `--bg-danger-primary` | `#BF2C22` | `#DB3E33` | white text 5.8 / 4.2 |

Three findings from the check shape the rules for new screens.

- Plane's field borders reach only 1.2 to 1.6 to 1. New screens draw every input, select and outlined button with `--border-control`, which passes the 3 to 1 rule for controls.
- White text on Plane's dark accent button is 3.3 to 1 (`variables.css:498` with `:592`). Section 2.2 replaces the accent values in both themes, which fixes this on Plane's own screens too.
- White text on the success fill is 3.9 (light) and 2.8 (dark), and on the dark danger fill 4.2. New screens never put text on a success fill. In the dark theme they use the danger-outline button, never the filled one.

### 2.2 Brand colour: one colour in, checked tokens out

An org admin stores one colour, the **seed** (FR-01.1). propel already supports a brand ramp driven by one colour (`variables.css:788-801` and `:821-834`), and Plane has a per-person version of it (`packages/utils/src/theme/theme-application.ts:94`). That code picks white or black text by a luminance threshold of 0.5 (`theme-application.ts:41`), which allows contrast as low as 1.9 to 1, and it leaves Plane's dark-theme button at 3.3 to 1, so we do not reuse it. The web app still fetches the brand before first paint, as `design.md` section 11.3 describes, but passes the seed to our own function, `applyBrand` in `apps/web/orgdesk/`, which sets the tokens below on the root element for both themes. The server runs the same calculation for the warning. The mockup contains a working version of the function. No Plane file changes beyond the one call site.

Work in OKLCH. Let the seed be `(L, C, H)`. A shade keeps `H` and `C` and changes `L`; if a shade falls outside sRGB, reduce `C` until it fits.

| Role | Tokens set | Light theme | Dark theme | Guaranteed |
|---|---|---|---|---|
| Fill: primary button, selected marker, done stop | `--bg-accent-primary`, `--brand-default`, `--border-accent-strong` | The seed if it has 4.5 to 1 against `#F2F2F3`; otherwise lower `L` in steps of 0.005 until it does | The lightest shade on which `#FAFAFA` text has 4.6 to 1 | Button text at least 4.5; fill against any surface at least 3.3 |
| Fill, hover and pressed | `--bg-accent-primary-hover`, `-active` | `L − 0.06`, `L − 0.12` (lighter by 0.22 and 0.30 when `L` is under 0.2) | `L − 0.02`, `L − 0.05` | Button text at least 4.9 |
| Accent text, links, accent icons, focus ring | `--txt-accent-primary`, `--txt-accent-secondary`, `--txt-link-primary`, `--txt-icon-accent-primary` | Fill with `L − 0.06` | Raise `L` from the fill until 4.5 to 1 against `#222425` and against the subtle hover background | At least 4.5 on every surface and on the subtle background |
| Subtle background: selected row, note | `--bg-accent-subtle`, `--brand-200` | `L 0.97`, `C × 0.14` | `L 0.25`, `C′ × 0.36` | Text roles above stay at least 4.5 on it |
| Subtle hover | `--bg-accent-subtle-hover`, `--brand-300` | `L 0.943`, `C × 0.29` | `L 0.30`, `C′ × 0.45` | Same |
| Subtle border | `--border-accent-subtle` | `L 0.90`, `C × 0.5` | `L 0.40`, `C′ × 0.6` | Decoration only |

`C′` is `C` capped at 0.13. `--txt-on-color` stays white, because Plane also uses it on danger fills.

Checked results for five seeds:

| Seed | Light fill, white text | Light accent text on white / on subtle | Dark fill, text on it / fill on surface | Dark accent text on surface / on `#222425` / on subtle |
|---|---|---|---|---|
| `#0B6B6B` ink teal, the default | `#0B6B6B` 6.3 | `#005959` 8.2 / 7.5 | `#287D7D` 4.7 / 3.8 | `#51A2A1` 6.2 / 5.2 / 5.3 |
| `#006399` Plane's blue | `#006399` 6.5 | `#00527F` 8.4 / 7.7 | `#2376AE` 4.7 / 3.8 | `#4E9DD7` 6.3 / 5.3 / 5.4 |
| `#7A1F3D` maroon | `#7A1F3D` 10.0 | `#67082E` 12.7 / 11.6 | `#B2526C` 4.7 / 3.8 | `#D8758D` 6.0 / 5.1 / 5.3 |
| `#0B1F4B` navy | `#0B1F4B` 16.0 | `#020F3A` 18.6 / 17.0 | `#5872A6` 4.6 / 3.8 | `#7A95CB` 6.1 / 5.2 / 5.3 |
| `#F5B400` amber, too light | `#906800` 5.0 (the seed itself gives 1.8) | `#7A5800` 6.5 / 6.0 | `#946B00` 4.6 / 3.8 | `#BF8B00` 6.1 / 5.1 / 5.3 |

The pressed state of the dark fill drops to 2.7 to 1 against a raised card. It lasts as long as the press and the label stays above 5 to 1.

**The warning (FR-01.4).** When the seed has less than 4.5 to 1 against `#F2F2F3`, the Branding page says so and names the nearest readable shade, which is the light fill from the table. The admin can take that shade as the new main colour or keep their own. If they keep it, buttons and links still use the readable shade. The exact colour then appears only where no small text depends on it: the band on the sign-in page, the header bar of emails and the cover band of PDFs. Text on those bands is white or `#0F0F10`, whichever has more contrast; one of the two always reaches 4.5.

**Rules that follow.** The default seed is `#0B6B6B`, so an unbranded install does not look like Plane. Plane's per-person "custom" theme is hidden, because it would override the organization's colour and its guarantee; people still choose light, dark, the two high-contrast themes or the system setting (`apps/web/app/root.tsx:76`). The main colour never carries a status, because any hue an admin picks collides with one of success, warning, danger or info.

### 2.3 Status colour families

Statuses use propel's `Badge` variants, which map to the label tokens. Every pair passes in both themes.

| Family | `Badge` variant | Light text on background | Dark text on background |
|---|---|---|---|
| Grey | `grey` | `#525252` on `#EDEDED`, 6.7 | `#B3B3B3` on `#383838`, 5.6 |
| Yellow | `yellow` | `#65490B` on `#F8E6BF`, 6.8 | `#E9B035` on `#402E07`, 6.7 |
| Orange | `orange` | `#A34400` on `#FFF0E5`, 5.6 | `#FFA666` on `#471E00`, 7.5 |
| Indigo | `indigo` | `#1A4EB7` on `#E4ECFB`, 6.3 | `#799FEC` on `#0E2A62`, 5.2 |
| Emerald | `emerald` | `#25743B` on `#E4F6E9`, 5.1 | `#6CD088` on `#11361C`, 7.0 |
| Crimson | `crimson` | `#A5261D` on `#FBEAE9`, 6.2 | `#E8847D` on `#5F1611`, 5.0 |

### 2.4 Chart colours (new tokens)

Charts do not use the main colour. They use eight fixed series colours, assigned in order and never cycled: `--chart-1` to `--chart-8`.

| | 1 | 2 | 3 | 4 | 5 | 6 | 7 | 8 |
|---|---|---|---|---|---|---|---|---|
| Light | `#257DE0` | `#F47230` | `#00B894` | `#F2A600` | `#EE7FAC` | `#008A17` | `#6A4CE2` | `#EC4647` |
| Dark | `#338CED` | `#E76624` | `#00A888` | `#D28E05` | `#E24D8B` | `#0AAC23` | `#9887EF` | `#EB6263` |

Both sets pass the palette validator on our surfaces (`#FFFFFF` and `#141415`) for colour-blind and normal-vision separation of neighbours. Four light colours are under 3 to 1 against white, so every chart with two or more series has a legend, labels its line ends or bar tips, and offers "Show as a table". A ninth series folds into "Other". Text in charts uses text tokens, never a series colour. One y-axis per chart.

### 2.5 Type

| Style (propel name) | Use | Latin: size / line height | Arabic: size / line height |
|---|---|---|---|
| `text-h2-semibold` | Portal question, sign-in title | 28 / 1.2 | 28 / 1.45 |
| `text-h4-semibold` | Page title | 20 / 1.2 | 21 / 1.45 |
| `text-h6-semibold` | Dialog title, card value label | 16 / 1.3 | 17 / 1.45 |
| `text-body-sm-semibold` | Section heading | 14 / 1.54 | 15 / 1.7 |
| `text-body-sm-regular` | Portal, forms, all phone layouts | 14 / 1.54 | 15 / 1.7 |
| `text-body-xs-regular` | Dense work screens: tables, queues, settings | 13 / 1.54 | 14 / 1.7 |
| `text-caption-md-regular` | Metadata, help text | 12 / 1.2 (1.5 when it wraps) | 13 / 1.5 |
| `text-caption-sm-medium` | Rail labels only | 11 / 1.2 | 12 / 1.5 |

- **Latin** stays Inter Variable, self-hosted through Fontsource as today (`apps/web/app/root.tsx:30-33`). The Arabic typeface is bundled the same way, so no page asks another server for a font, image or script (NFR-06). Weights are propel's: 450 regular, 500 medium, 600 semibold.
- **Arabic** is IBM Plex Sans Arabic, weights 400, 500 and 600. Its licence is the SIL Open Font License 1.1, which allows self-hosting and embedding in PDFs. It was chosen over Noto Sans Arabic for three reasons: its vertical proportions were drawn to sit beside a Latin sans, which suits Plane's 28 px controls; it ships as static files, which the PDF renderer chosen in `design.md` (ADR-011) can register; and IBM Plex Mono from the same family is already bundled. Noto Sans Arabic is the fallback if the M1 rendering test fails (section 12).
- The font stack in Arabic is `"Inter Variable", "IBM Plex Sans Arabic", system-ui, sans-serif`. Latin letters and digits inside Arabic text come from Inter, Arabic letters from Plex.
- Arabic rules: one step larger than Latin up to 20 px; never below 12 px; letter spacing always 0; no italics and no uppercase, so emphasis is weight or colour; headings are at most 600.
- Numbers use `tabular-nums` in table columns and time targets only.
- Inputs on phones are 16 px, so iOS does not zoom the page on focus.

### 2.6 Spacing, radius, elevation, motion

| | Values | Source |
|---|---|---|
| Spacing | 4 px base: 4, 8, 12, 16, 24, 32, 48. Page padding 21.6 px desktop, 16 px phone. Header 52 px. | Tailwind scale; `--padding-page`, `--height-header` in `variables.css` |
| Control height | 24, 28 (default), 32, 36, 40 px. Phone: 44 px for every tappable control in the portal, request detail and approvals. | `--control-height-*`; 44 px is new, applied by a `touch` size on our components |
| Radius | 4 px small controls, 6 px controls, 8 px cards and panels, 12 px dialogs, 16 px top corners of a phone bottom sheet, full for avatars. | `--control-radius-*`, `rounded-lg`, `rounded-xl` |
| Elevation | Borders separate; shadows only lift. `shadow-raised-200` for a selected segment or dragged card, `shadow-overlay-100` for popovers, `shadow-overlay-200` for dialogs. | `--shadow-*` |
| Motion | 150 ms colour change on hover and press. 200 to 250 ms ease-out for popovers, drawers, toasts. One orchestrated motion: on opening a request, the completed part of the route draws once in 450 ms. Nothing else moves by itself. With `prefers-reduced-motion`, nothing moves. | propel `--animate-*`; the route animation is new |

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
9. **Tables, boards, forms and navigation mirror.** The first column, the rail and the sidebar are on the right. Board columns run right to left.
10. **Time axes do not mirror.** FR-07 keeps Gantt time running left to right. The same rule applies to every plotted time axis (line charts, workload, Gantt), so the product never has two time directions. In the Gantt, the task list moves to the right and the timeline scrolls as before. Chart titles, legends and labels are in Arabic and aligned to the start. Bar lists made of rows mirror, because they are tables. This is to be confirmed with Arabic readers (section 10).
11. **PDFs and emails** use the report's or recipient's language, the same two typefaces embedded, and the same rules 6 to 8.

## 3. Information architecture

### 3.1 The shell

Plane's shell is kept: a rail of areas at the start edge, a sidebar for the current area, and the main surface (`apps/web/app/(all)/[workspaceSlug]/(projects)/layout.tsx:18-25`). The rail exists but is switched off and holds one item, Projects (`apps/web/lib/app-rail/provider.tsx:25`, `apps/web/components/navigation/app-rail-hoc.tsx:24-31`). We switch it on and add our areas through the same list. On phones the rail and sidebar are replaced by a bottom tab bar (section 7).

A rail item appears only when the person has something in that area. The order never changes.

| Rail item | Appears for | Sidebar | Pages |
|---|---|---|---|
| **Requests** | Everyone | New request, Home, My requests, Drafts. For resolvers and department managers: Queues, one per department. For department managers, under each queue: Request types, Time targets, Automation, Department settings | Portal home, request form, request detail, department queue, request type builder |
| **Approvals** (with a count) | Anyone who is an approver in a published request type, is a stand-in, or has a decision waiting | None; the page is a list beside a detail | My approvals |
| **My work** | Everyone | None; sections on one page | My work, personal tasks, timesheet |
| **Projects** | Members of at least one project, and anyone who may create one | Plane's project sidebar (`apps/web/app/(all)/[workspaceSlug]/(projects)/sidebar.tsx:35`), plus Clients, Project health, Workload, Templates | Plane's project screens, Gantt, clients, reports |
| **Dashboards** | Anyone with a dashboard, or who may create one | My dashboards, Shared with me | Dashboard, card editor |
| **Settings** (bottom, as today at `apps/web/components/navigation/app-rail-root.tsx:58-66`) | Everyone | Me: Profile, Language and theme, Notifications, Leave and stand-in. Organization, for org admins only: Overview, People, Groups, Departments, Roles, Audit log, Branding, Email, Sign-in, Background jobs, About | Settings pages |

### 3.2 What each person sees

| Person | Rail | First screen | Where their main job is |
|---|---|---|---|
| Employee who only requests | Requests, My work, Settings | Portal home | Portal home |
| Approver | adds Approvals | Portal home with a strip "3 requests are waiting for your decision" | My approvals |
| Resolver | adds a queue under Requests | Their department queue | Department queue, then request detail |
| Department manager | as resolver, plus builder pages and usually Dashboards | Their department queue | Queue, Request types, Dashboards |
| Project manager | adds Projects, Dashboards | Projects | Project screens, Gantt, Reports |
| Org admin | adds Organization in Settings | Whatever their other roles give | Settings, Organization |

The first screen after the very first sign-in is the portal home. After that, a person lands on the area they used last. An org admin with no other role sees the same three rail items as an employee, plus Organization in Settings; nothing in the shell suggests they can read content.

### 3.3 Decisions

- **Org admin pages live in the web app, under Settings, Organization.** `design.md` keeps Plane's admin app at `/god-mode` as the emergency console only (ADR-015). Its existing Email and Authentication pages stay as they are (`apps/admin/app/(all)/(dashboard)/email/email-config-form.tsx:64-108`), so an admin who is locked out by a wrong sign-in or SMTP setting can still fix it there. Rejected: all admin pages in the admin app, because it needs a second sign-in for daily work and cannot link into departments and projects.
- **Department manager pages live with the queue,** not in Settings, because a manager thinks "my department", not "configuration".
- **Project-level set-up stays in Plane's project settings** (`packages/constants/src/settings/project.ts:34-106`), with four added entries: Work item types, Custom fields, Automation, Budget.
- **My approvals is its own rail item,** not a tab of My work, so a waiting decision is one click from anywhere and carries a visible count (FR-14.1). My work repeats the count and links to it (FR-29.4).
- **Plane's workspace Members page is replaced by People.** No one is a Plane workspace admin (`design.md` section 1), so the old page has no user.

## 4. Status language

One rule covers every screen, email and PDF: **the text says the status, the icon shape repeats it, and the colour says whose move it is.** A status is never shown by colour alone, and never by icon alone outside the route.

| Status (FR-13.1) | Icon (propel name; shape) | Family: whose move | Notes |
|---|---|---|---|
| Draft | `CircleDashedOutline`; dashed ring | Grey: nobody yet | Only its requester sees a draft |
| Waiting for approval | `HourglassOutline`; hourglass | Yellow: approvers | Always followed by the step, see below |
| Changes requested | `UndoOutline`; return arrow, mirrored in Arabic | Orange: the requester | Shown with the approver's comment and an "Edit and send again" button |
| Open | `CircleOutline`; empty ring | Indigo: the department | |
| In progress | `StartedGroupIcon`; half-filled ring | Indigo: the department | |
| Waiting for requester | `PauseOutline`; pause | Orange: the requester | The resolution target shows "Paused" |
| Resolved | `TickCircleOutline`; ring with a check | Emerald: done, requester may confirm | |
| Closed | `CheckDoneOutline`; double check | Grey: nobody | |
| Rejected | `CloseCircleOutline`; ring with a cross | Crimson: stopped by a decision | Shown with the reason |
| Cancelled | `BlockingOutline`; ring with a slash | Grey: nobody | |

**Approval steps.** While a request waits for approval, the badge is followed by a sentence in the same line: "Waiting for approval", then "Step 2 of 3: IT budget. Waiting for Huda Al-Sayed since Tuesday." In a table cell or email subject, where there is one line, it is written as FR-13.2 has it: "Waiting for approval (step 2 of 3: IT budget)". Lists add the `MiniRoute`, a row of short marks: filled for a finished step, an outlined taller mark for the current one, a thin outline for the rest.

**The approval route.** The full `ApprovalRoute` is an ordered list of stops: Submitted, each approval step, the department's work, Done. It runs along the top of request detail on wide screens and down the page on narrow ones.

| Stop state | Marker | Line to the next stop | Text |
|---|---|---|---|
| Finished | Filled accent circle with a check | Solid | Who decided and when: "Approved Tue 15 Dec" |
| Current | Accent ring with a centre dot, label in semibold | Dashed | "Waiting for 2 days" in the yellow family's text colour |
| Not started | Thin neutral ring | Dashed | Who will be asked: a person, or "Any one of Finance approvers" |
| Skipped (FR-12.9) | Dashed neutral ring with a skip arrow | Dashed | "Skipped: the price is under 1,500 USD" |
| Sent back | Orange circle with the return arrow | Stops here | The comment |
| Rejected | Crimson circle with a cross | Stops here | The reason |

Further marks on a stop: "Sara for Omar" when a stand-in decided (FR-16.4); a warning triangle and "Asked the department managers because no approver was active" for a fallback (FR-12.11); "Everyone must approve: 2 of 3 so far" for an all-must-approve step. Screen readers get the state as words before each stop ("Done:", "Current step:"), and the current stop has `aria-current="step"`.

**Working statuses (FR-13.5).** A department's own status, such as "Waiting for supplier", shows its own name with the icon and family of the standard status it is linked to.

**Time targets.** `TimeTargetMeter` is an icon and a short text: clock and "1d 3h left"; warning triangle and "35m left" in warning text from 80% (FR-15.5); alert circle and "Late by 1h 20m" in danger text, semibold; pause and "Paused"; check and "Target met". **Project health** (FR-27.3) uses the same pattern: check and "On track" (emerald), warning triangle and "At risk" (yellow), alert circle and "Late" (crimson).

## 5. Component inventory

"Existing" means used as it is. "Extended" means a Plane or propel part gains a variant or a wrapper. "New" lives in `apps/web/orgdesk/components/`.

### Atoms

| Component | Status | Built from | FR |
|---|---|---|---|
| Button, IconButton, TextButton, SplitButton | Existing | propel `components/button` and siblings; variants `primary`, `secondary`, `ghost`, `danger`, `danger-outline` | all |
| InputField, TextAreaField, NumberField, Select, Combobox, Checkbox, Radio group, Switch, Calendar | Existing | propel `components/*-field`, `select`, `combobox`, `switch`, `calendar` | all forms |
| Badge | Existing | propel `components/badge`, 13 variants | 13, 27 |
| Avatar, AvatarGroup, Tooltip, Popover, Menu, Skeleton, LinearProgress, Banner, Toast | Existing | propel | all |
| RequestStatusBadge, HealthBadge | New (thin wrapper) | Badge plus the table in section 4 | 13.1, 13.2, 13.5, 27.3 |
| ItemCode | Extended | `apps/web/components/issues/issue-detail/identifier-text.tsx:28` plus `<bdi dir="ltr">` | 07 |
| UserText, DirIcon | New | `dir="auto"` wrapper; mirroring list | 07.2, 07.4 |
| TimeTargetMeter | New | Icon and text | 15.5 |
| RatingInput | New | Radio group of five stars | 08.1, 18.3 |
| MiniRoute | New | Part of ApprovalRoute | 13.2 |
| StatTile | Extended | `apps/web/components/analytics/insight-card.tsx` | 20.2 |

### Components

| Component | Status | Built from | FR |
|---|---|---|---|
| **ApprovalRoute** (a stepper) | New | none | 11.2, 11.4, 12.4, 12.9, 12.11, 13.2, 16.4 |
| **DecisionBar** | New | Button, TextAreaField | 12.7, 12.8, 12.10, 14.1, 16.4 |
| **AudiencePicker** | New | propel Combobox with typed chips | 03.5, 09.6, 10.3, 12.2, 20.9 |
| **AccessExplainer** | New | propel Drawer, List | 04.5, 11.7 |
| **FormRenderer** | New | propel fields, FieldInput | 09.3, 09.4, 11.2 to 11.5 |
| **FormBuilder** | New | `packages/blocks/src/common/sortable/sortable.tsx:67` | 09.2 to 09.5 |
| **ApprovalChainEditor** | New | Sortable, AudiencePicker, ConditionBuilder | 12.1 to 12.3, 12.9, 15.6 |
| **ConditionBuilder** (nested groups) | Extended | `apps/web/components/rich-filters/filters-row.tsx:34`; the store already models groups but accepts only AND (`packages/shared-state/src/store/rich-filters/filter-helpers.ts:255-259`) | 10.1, 10.2, 09.3, 12.9, 17.1, 20.6 |
| **FormulaEditor** | New | none | 19.6 |
| FieldEditor | New | propel Dialog, BilingualField | 08.1 to 08.3 |
| FieldInput (one per field type) | Extended | `packages/blocks/src/property-select/` for date, person, dropdown, labels; new inputs for money, rating, progress, link, file, relation | 08.1, 08.4 |
| BilingualField | New | Two InputFields with a language tab | 07.3 |
| **DashboardGrid, DashboardCard, CardEditor** | New | Charts from `packages/blocks/src/charts/` (`bar-chart/root.tsx:28`, `line-chart/root.tsx:26`, `pie-chart/root.tsx:16`) | 20 |
| BrandPreview, ContrastNotice | New | `packages/blocks/src/common/color-picker/color-picker.tsx:16` for the picker | 01.3, 01.4 |
| EmergencyAccessDialog | New (composition) | propel AlertDialog, TextAreaField; the banner is propel Banner | 04.11 |
| Comment box, activity list | Extended | `packages/blocks/src/comment-box/comment-box.tsx:33`, `packages/blocks/src/activity/timeline.tsx`; adds a "Private note" mode | 11.4, 13.6 |
| Personal task row and quick add | Extended | `apps/web/components/issues/issue-layouts/quick-add` | 29.1 |
| Gantt: dependency line, baseline bar, milestone marker, day view, MoveImpactDialog | Extended | `apps/web/components/gantt-chart/root.tsx:40`, views in `apps/web/components/gantt-chart/views/` | 22 |
| ReportBuilder, PaperPreview | New | propel fields | 23 |
| CsvImportWizard | New | propel Table, Select | 28.1, 28.3 |
| RuleEditor | New | ConditionBuilder, Select | 17.1 to 17.3 |
| Timer, TimesheetGrid | New | propel Table, NumberField | 25 |
| WorkloadGrid (a heat map) | New | none | 26 |
| BottomTabBar, StickyActionBar | New | none | 11.6, NFR-10 |
| Empty states | Existing | `packages/blocks/src/empty-state/detailed-empty-state.tsx:29`, `compact-empty-state.tsx:28` | all |
| Confirm dialogs | Existing | `packages/blocks/src/dialog/confirm-dialog.tsx`, `type-to-confirm-dialog.tsx` | 02.6, 08, 29.5 |

Truly new, in short: ApprovalRoute, DecisionBar, AudiencePicker, AccessExplainer, FormBuilder, FormRenderer, ApprovalChainEditor, FormulaEditor, the dashboard trio, BrandPreview with ContrastNotice, ReportBuilder with PaperPreview, CsvImportWizard, RuleEditor, Timer and TimesheetGrid, WorkloadGrid, BottomTabBar with StickyActionBar, and seven small atoms.

### Templates

| Template | Status | Source | Used by |
|---|---|---|---|
| App shell: rail, sidebar, main | Extended | `layout.tsx:18-25`, `app-rail-root.tsx:27` | every signed-in page |
| Detail page: main column and details column | Existing | `apps/web/components/issues/issue-detail/root.tsx:241-253` | request detail, task detail, client page |
| Settings page | Existing | `apps/web/components/settings/content-wrapper.tsx:19`, `heading.tsx:22`, `control-item.tsx:17`, `sidebar/item.tsx:47`, `mobile/nav.tsx:22` | all Organization and Me pages |
| Work item views: list, board, calendar, table, timeline | Existing | `apps/web/components/issues/issue-layouts/` | project tasks, saved views (FR-10.4) |
| List beside detail | New | none | My approvals |
| Builder: palette, canvas, inspector | New | none | request type form, dashboard editing |
| Sign-in page with brand band | Extended | `apps/web/components/auth-screens/auth-base.tsx:17`, `packages/blocks/src/auth/oauth/oauth-options.tsx:27` | sign-in |
| PDF page set: cover, section, table, timeline | New | in the live renderer | reports, dashboard export |
| Email frame with brand header | Extended | Plane's email templates | FR-14.5 |

Pages are listed with their features in section 9.

## 6. Key screens

Wireframes show the left-to-right layout. Arabic is the mirror image except where section 2.7 says otherwise. "No access" always means the same page as "not found" (FR-04, edge cases): "This page does not exist, or you do not have access to it." with a link to the person's first screen.

### 6.1 Portal home (FR-11.1, 11.4, 13.7, 18.3)

```
[rail] [sidebar        ] | Requests > Home                              (search) (bell) (me)
       [+ New request  ] |
       Home              |  What do you need, Sara?
       My requests   3   |  [ (search) Search, for example laptop or leave              ]
       Drafts        1   |
                         |  Your requests            See all 7 |  All request types
                         |  +--------------------------------+ |  IT ------------------------------------
                         |  | IT-142 New laptop for design.. | |  (i) New device                 Up to 3 approvals  >
                         |  | [Waiting for approval] [=|-]   | |      A laptop, monitor, phone or accessory
                         |  | Step 2 of 3: IT budget.        | |  (i) Something is broken        No approval needed >
                         |  | Waiting for Huda Al-Sayed.     | |  HR ------------------------------------
                         |  +--------------------------------+ |  (i) Leave                      1 approval         >
                         |  | FAC-31 Replace my desk lamp    | |  ...
                         |  | [Resolved]  Is it fixed?       | |
                         |  | [Yes, close it] [Reopen]       | |
```

Phone:

```
(O) OrgDesk                 (bell)(me)
What do you need, Sara?
[ (search) Search ...              ]
Your requests              See all 7
[ IT-142 New laptop ...            ]
[ FAC-31 ... [Yes, close it][Reopen]]
All request types
IT
 (i) New device                    >
     A laptop, monitor, phone ...
     Up to 3 approvals
[Requests]   [My work]   [More]
```

- **Chosen:** a question, a search field, then two columns in reading order: the person's own requests first and narrow, all request types second and wide. On a phone the same order stacks. **Rejected:** a grid of category tiles, because it needs a second click to reach any type, mirrors poorly and looks like every help desk template.
- The search filters the list as the person types, in both languages at once. A request that needs the requester's answer (resolved, or changes requested) shows its buttons in the card.
- **Empty:** no requests yet: "You have not asked for anything yet. Pick a request type to start." No types available: "No request types are open to you yet. Ask {support contact}." Search with no match: "No request type matches that. Try another word, or write to {support contact}."
- **Loading:** three skeleton cards and six skeleton rows. **Error:** "The list did not load." with Retry; the person's own requests and the types load separately, so one can fail alone.

### 6.2 Request form (FR-09.3, 11.2, 11.3, 11.5, 11.7, 12.4, 18.2)

```
Requests > New device                                                     Draft saved 10:42
New device                                              |  What happens after you send
For: [ Me (Sara Haddad)            v ]                  |   o Manager approval    Omar Khalil
Before you ask                                          |   o IT budget           Huda Al-Sayed
  > How to check if your laptop is under warranty       |   o Finance             only above 1,500 USD
Device *              ( ) Laptop ( ) Monitor ( ) Phone  |   o IT does the work    target 3 working days
Estimated price *     [ 1,850      ] USD                |
Needed by             [ 5 Jan 2027 ]                    |  Who will be able to read this
Reason *              [                              ]  |   You, Omar Khalil, Huda Al-Sayed,
Attachment            [ Add a file ]  quote.pdf  x      |   Finance approvers (4), IT resolvers and managers (8)
                                                        |   Org admins cannot read it.
[ Send request ]  [ Save draft ]                        |
```

- **Chosen:** one page with sections, the route and the readers list beside it and updating as answers change (a price above the limit adds the Finance stop). **Rejected:** a step-by-step wizard, because it hides how long the form is and cannot show a question appearing because of an earlier answer.
- On a phone the two side panels become two collapsed rows above a sticky bar with Send request. Required questions are marked with an asterisk and the word "required" for screen readers. A hidden question is not required (FR-09, edge case).
- After sending, the person lands on request detail with a banner: "Sent. Your request is IT-142." The route there is the "what happens next" of FR-11.2. Send request is disabled while sending and shows "Sending…", so two presses make one request.
- **Empty:** none. **Loading:** skeleton fields. **Error:** each wrong answer has its message under the field, and a summary above the buttons says "2 answers need fixing" with links. A refused file says "quote.pdf is 31 MB. The limit is 25 MB." If saving fails: "Not sent. Your answers are still here. Try again."
- **No access:** a type that was retired or closed to the person shows "This request type is no longer available." with a link to the portal.

### 6.3 Request detail, as each person sees it (FR-04.6, 04.10, 11.3, 11.4, 12, 13, 15, 16, 18.3, 25.1)

```
Requests > My requests > IT-142
IT-142  New device, IT                                             [Add a comment] [Cancel request]
New laptop for design work
[Waiting for approval]  Step 2 of 3: IT budget. Waiting for Huda Al-Sayed since Tuesday.
+-----------------------------------------------------------------------------------------------+
| (v)------------(v)------------(o)- - - - - - o - - - - - - - o - - - - - - - o                |
| Submitted     Approval 1     Approval 2     Approval 3      IT does         Done              |
| Mon 14 Dec    Manager        IT budget      Finance         the work        Closes after      |
| by you        Omar Khalil    Huda Al-Sayed  Any one of      Target: 3       you confirm       |
|               Approved Tue   Waiting 2 days Finance appr.   working days                      |
+-----------------------------------------------------------------------------------------------+
Your answers                                          | Who can read this
 Device           Laptop, 16-inch, 32 GB memory       |  You; Omar Khalil, Huda Al-Sayed; Finance approvers (4);
 Estimated price  1,850 USD                           |  IT resolvers and managers (8)
 Reason           My current laptop is five years ... |  (lock) Org admins cannot read it. Share with org admins
Conversation                                          | Details
 (OK) Omar Khalil approved step 1 ...                 |  Sent Mon 14 Dec 2026 · Priority Medium
 [ Write a comment ...                    ] [Send]    |  Time target: starts when approved
```

| Part | Requester | Approver | Resolver and department manager |
|---|---|---|---|
| Header actions | Add a comment, Cancel request (until resolved) | None in the header | Take or Assign, status, priority; managers also Reassign |
| Bottom of the page | When resolved: "Is it fixed?" with Yes, close it and Reopen, then the rating (1 to 5 stars and an optional comment, changeable for 7 days) | The DecisionBar, pinned: Approve, Send back, Reject (section 6.4) | Comment box with two tabs: Reply to requester, Private note |
| Route | Full | Full, with earlier decisions and comments | Full |
| Answers | "Your answers"; editable only in Changes requested | "What Sara asked for", read-only | Read-only, plus the department's own fields |
| Conversation | Public comments and events | Public comments and events | Public and private. A private note has a lock icon, a dashed border and the line "Private note. The requester and approvers never see it." |
| Side column | Who can read this, Share with org admins, Details | Who can read this, Details | Time targets (two meters: respond, resolve), Linked tasks, Time logged, Who can read this |
| After their part | Keeps the page for good | Keeps read access to requests they decided | Sees it while it is in their queue |

- **Chosen:** a full page with the route as the first thing under the title. **Rejected:** Plane's side peek (`apps/web/components/issues/peek-overview/view.tsx:133`) as the main view, because at half width the route and the conversation fight for space. The peek stays for a quick look from the queue.
- Phone: the route runs down the page under the status line; answers become stacked label and value; header actions move to a sticky bar; the side column follows the conversation.
- **Empty:** a request with no comments says "No comments yet." **Loading:** skeleton for title, route and two blocks. **Error:** per block with Retry. A comment that fails to send stays in the box with "Not sent. Try again." **No access:** the not-found page. A requester who lost access to the type still opens their own requests (FR-11, edge case).

### 6.4 My approvals (FR-12.7, 12.8, 12.10, 14.1, 14.4, 16.2 to 16.5)

```
[rail]  My approvals                          | IT-142  Step 2 of 3: IT budget
        3 waiting for your decision,          | New laptop for design work
        oldest first                          | (SH) Sara Haddad   Waiting 2 days   [=|-]
        +----------------------------------+  |
        | IT-142 New laptop for design ... |  | What Sara asked for
        | (SH) Sara Haddad    1,850 USD    |  |  Device           Laptop, 16-inch, 32 GB memory
        | [=|-] Step 2 of 3   Waiting 2 d  |  |  Estimated price  1,850 USD
        +----------------------------------+  |  Reason           My current laptop is five years old ...
        | IT-145 Renew the design softw... |  | Earlier decisions
        | FIN-58 Stand at the spring ...   |  |  (OK) Omar Khalil approved step 1 ...
        |        [For Omar Khalil]         |  | --------------------------------------------------------
                                              | Comment (optional when you approve)   [                ]
                                              | Your decision is final and is recorded with your name.
                                              | [Reject] [Send back]                          [Approve]
```

Phone: the list fills the screen as cards. Tapping a card opens the detail full screen with a back button; the DecisionBar is a sticky bar with three 44 px buttons in the same order.

- **Chosen:** a list beside the selected request, so deciding the next one needs no page change, with the decision pinned under the content. **Rejected:** a table with Approve in each row, because it invites deciding without reading, and a decision cannot be undone (A-08).
- **DecisionBar.** Approve acts at once; the next request is selected and a toast says where the request went ("Approved. IT-142 moves to step 3, Finance."). Send back and Reject first swap the bar for a required text field ("What needs to change?" or "Why are you rejecting it?"), an explanation of the consequence, and a confirm button named for the action ("Send back to Sara", "Reject request"). Reject sits at the start edge and Approve at the end edge, apart.
- A stand-in sees a note above the content: "You are deciding for Omar Khalil, who is on leave until 24 Dec. The record will say 'Huda Al-Sayed for Omar Khalil'." A person never sees their own request here (FR-12.10).
- A link in an email opens this page with that request selected, after sign-in (FR-14.4).
- **Empty:** "Nothing is waiting for you. New requests that need your decision appear here and in your email." **Loading:** skeleton list and detail. **Error:** if someone else decided first: "Omar Khalil already approved this step. Nothing more is needed from you." and the item leaves the list. If the requester cancelled: the item disappears with a toast "IT-142 was cancelled by Sara Haddad." **No access:** not-found page.

### 6.5 Department queue (FR-13.3, 13.4, 13.5, 15.5)

```
Requests > IT queue
IT queue                                                                          [Filter]
8 open requests. 1 is late and 2 are close to their time target.
( Unassigned 3 | Assigned to me 1 | [All open 8] | Waiting for approval 5 )
Request                             Requester      Status            Priority  Assigned to   Time target
IT-139 Laptop will not start        Yousef Nasser  [Open]            Urgent    [Take]        (!) Late by 1h 20m
IT-144 VPN access for a new joiner  Lina Mansour   [Open]            High      [Take]        (/!\) 35m left to respond
IT-141 Replace a cracked monitor    Khalid Rahman  [In progress]     Medium    Mona Aziz     (clock) 1d 3h left
IT-130 Shared printer keeps jamming Omar Khalil    [Waiting for supplier] Medium Tariq Saleh (/!\) 2h left
IT-137 Email stopped syncing ...    Omar Khalil    [Waiting for requester] Medium Huda A.    (pause) Paused
```

- **Chosen:** a table sorted by time left, with a segmented control for the four views a resolver needs. **Rejected:** a board as the default, because columns hide the time target, which is the queue's ordering. Board and saved views remain available from the view menu (FR-10.4).
- "Waiting for approval" appears only for department managers (FR-13.3). Take assigns the request to the person at once; if someone was faster, the row updates and a toast says "Mona Aziz took IT-139 a moment ago."
- Phone: each row is a card with code, title, status, time target and Take. The segmented control scrolls sideways.
- **Empty:** "The queue is clear." For a view: "No unassigned requests." **Loading:** skeleton rows. **Error:** "The queue did not load." with Retry. **No access:** not-found page; a resolver never learns that requests are waiting for approval.

### 6.6 Request type builder (FR-04.9, 07.3, 09, 12.1 to 12.3, 12.9, 15.1, 15.6, 18.1)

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
- Preview opens the form as a requester would see it, with a language switch. Publish opens a checklist dialog; it refuses with "Add at least one resolver before publishing." when the list is empty (FR-09.7), and warns when a text has no Arabic or English. After publishing: "Published as version 4. Requests already sent keep version 3."
- Below 768 px the builder is read-only, with the line "Open this on a larger screen to edit."
- **Empty:** a new form shows "Add your first question from the list." **Loading:** skeleton panes. **Error:** unsaved changes stay in the page with "Not saved. Try again." **No access:** not-found page.

### 6.7 Audience picker (FR-03.5)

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

### 6.8 "Why does this person have access" (FR-04.5, 11.7)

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

### 6.9 Org admin overview and emergency access (FR-04.7, 04.8, 04.11, 04.12)

```
Settings > Organization > Overview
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

### 6.10 Branding with preview (FR-01)

```
Settings > Organization > Branding                                   [Discard] [Save]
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

### 6.11 Email relay (FR-30, FR-14.6, NFR-09)

```
Settings > Organization > Email                              [Send a test email] [Save]
Server *        [ smtp.example.org      ]      Port * [ 587 ]
Security        (o) TLS  ( ) SSL  ( ) None
Username        [                       ]  optional
Password        [ ••••••••  saved ]  Enter a new one to replace it.
Sender name *   [ OrgDesk               ]      Sender address * [ no-reply@example.org ]
+-- Test result ------------------------------------------------------------------+
| (x) The relay refused the sign-in. Check the username and password.             |
|     Details: 535 5.7.8 Authentication failed                                    |
+---------------------------------------------------------------------------------+
Emails not delivered                                                   [Retry all]
To                     Subject                          Tried    Reason
lina@example.org       IT-144 needs your decision       3 times  Mailbox full        [Retry]
```

- The fields and their order match Plane's console form (`apps/admin/app/(all)/(dashboard)/email/email-config-form.tsx:64-108`, test dialog at `test-email-modal.tsx:36`), so the two read as one design. Server and port inputs stay left to right in Arabic.
- The password is never shown or sent back; the field shows only that one is saved (FR-30.4). If the server's secret key changed: "The saved password can no longer be read. Enter it again."
- **Chosen:** test result inline under the form with the relay's reply in plain words and the raw reply as a detail. **Rejected:** a toast, because the admin needs the text while fixing the setting.
- **Empty:** no relay yet shows a Banner: "Email is not set up. Until it is, copy invitation links and send them yourself." The failure list says "Every email was delivered." **Loading:** skeleton. **Error:** per field. **No access:** org admins only.

### 6.12 Custom field editor (FR-08, FR-07.3)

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

### 6.13 Formula editor (FR-19.6)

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

### 6.14 Nested filters and saved views (FR-10)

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

### 6.15 Dashboard and card editor (FR-20)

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

### 6.16 My work and personal tasks (FR-29, FR-25.3)

```
My work                                              ( Today | Next 7 days | All )   ( Tasks | Timesheet )
Waiting for your decision   3                                             Open My approvals >
Personal tasks  (lock) Only you can see these
 [ ] Book flights for the March fair            Today        High
 [ ] Read the new travel policy                 Fri 18 Dec   Low      (repeat) weekly
 [ + Add a personal task ...                                 ]
Assigned to me
 [ ] PRJ-212 Draft the home page copy           Website renewal      Mon 21 Dec
Requests to resolve
 IT-137 Email stopped syncing on my phone       [Waiting for requester]   (pause) Paused
```

- **Chosen:** one page in four sections in a fixed order, with a quick-add row for personal tasks. **Rejected:** four tabs, because the point of the page is to see the day in one look. Sections with nothing in them collapse to their heading.
- A personal task opens in a side panel with title, notes, due date, priority, checklist, reminder and repeat. It has no assignee field and no share control. "Move to a project" asks: "Move 'Book flights' to Website renewal? Its 14 members will see it. You cannot make it personal again." with Cancel and Move task.
- **Empty:** personal tasks: "Nothing here yet. Add your own tasks; nobody else can see them." **Loading:** each section loads by itself with skeleton rows. **Error:** per section with Retry. **No access:** does not apply; the page shows only the person's own things.

### 6.17 Gantt (FR-22)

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
- Below 768 px the timeline is read-only and opens in week view. **Empty:** "No tasks have dates yet. Give a task a start and an end to see it here." **Loading:** skeleton bars. **Error:** Retry. **No access:** a task in a project the person cannot open shows as a hatched bar labelled "Task you cannot open", with no title, people or link (section 10, conflict 9).

### 6.18 PDF report builder (FR-23, FR-07.5)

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

### 6.19 People and invitations (FR-02, FR-03, FR-04.5)

```
Settings > Organization > People                                   [Import CSV] [Invite people]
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
- Deactivate opens a dialog that lists what depends on the person before anything happens (FR-02.6): "Omar Khalil is the only approver of 'Leave' step 1, has 4 open requests assigned and 2 decisions waiting." with a link to each, then Deactivate. The last org admin's Deactivate is disabled with the reason beside it.
- A manager choice that would make a loop is refused in the field: "Sara Haddad already reports to Lina Mansour, directly or through others."
- **Chosen:** a table with three tabs. **Rejected:** an organization chart as the main view, because admins search by name far more often than they browse the tree.
- **Empty:** Invitations: "No open invitations." **Loading:** skeleton rows. **Error:** CSV import shows a preview with a problem list before anything is saved: "Row 14: 'hr-team' is not a group." **No access:** org admins only. Department managers get the same table limited to their department's members (FR-03.4).

### 6.20 Other screens

Each is built from existing templates. The layout decision is in the last column.

| Screen | FR | Built from | Decision |
|---|---|---|---|
| Sign-in | 01.2, 05 | Sign-in template with brand band | Two panes: the band with logo, name and support contact; the sign-in buttons. Refusals say what to do: "This Google account is not on example.org. Use your work account." and "You have not been invited yet. Ask {support contact}." |
| Groups, Departments | 03 | Settings page, propel Table, AudiencePicker | List beside members. Deleting a group in use is refused with the list of places that use it. |
| Roles and grants | 04.1 to 04.4, 04.14 | Settings page | A role is a checklist of permissions grouped by area. A grant row reads as a sentence: "IT support are Resolvers in the IT department." For everyone except org admins, permissions the person lacks are disabled with the reason. Org admins are the one exception (`design.md` section 15, conflict 1); when they grant themselves access the dialog of section 6.9 appears. |
| Audit log | 06 | propel Table, Plane's filter row | Columns: when, who, what, where from, before and after. Items appear as codes only. For an item the admin cannot open, the row shows the time, action, department and code, and hides who acted and the details (`design.md` section 15, conflict 2). "Open" is offered only if the admin may open the item, otherwise "Open with emergency access". Export from the header. No edit or delete control exists. |
| Sign-in methods | 05.6, 05.7 | Settings page; the console's pages stay (`apps/admin/app/(all)/(dashboard)/authentication/`) | One card per method with a switch and "Test". The last working method's switch is disabled with the reason. |
| Background jobs | NFR-09, 14.6 | propel Table | Failed jobs with Retry. A Banner in Settings, Organization shows while any job keeps failing. |
| Notifications, and Leave and stand-in | 14.2, 14.3, 16.1 | Plane's notifications page (`apps/web/components/workspace-notifications/root.tsx:30`); Settings page | Notification switches are grouped as "Needs your action" (always on, disabled) and "For your information". Leave is two dates and one person. |
| Automation rules | 17 | RuleEditor, ConditionBuilder | A rule reads top to bottom: When, Only if, Then. No approve, reject or skip action is offered (FR-17.5). Each rule shows its last runs and failures. |
| Help links | 18.1, 18.2 | Tab of the request type builder | Rows of title (EN, AR) and an https address. |
| Rating | 18.3 | RatingInput on request detail | Five stars as a radio group with the words "1 of 5" to "5 of 5", and an optional comment. |
| Clients | 21 | Detail page template | Client page: projects with progress, contacts, past reports. Contacts are hidden from people without a project of that client. Archive, never delete, when projects exist. |
| Templates and recurring tasks | 24 | Plane's project create dialog; a "Repeat" row in task and personal task detail | "Save as template" lists what is and is not copied. Creating from a template asks only for the new start date. |
| Time tracking | 25 | Timer in the top bar; TimesheetGrid on My work | One running timer, visible on every page. The timesheet is a week table of items by days. A timer left 12 hours stops and asks for the right time. |
| Workload | 26 | WorkloadGrid | People by days or weeks; each cell shows hours as a number and a fill. Over capacity has a danger outline and the text "9h of 8h". "Other work" is one grey row without details. |
| Budgets and project health | 27 | propel Table, HealthBadge | One table of projects with health, progress, dates, budget and manager. Money columns are absent for people without permission. Changing health asks for a reason. |
| CSV import and export | 28 | CsvImportWizard; Plane's exporter (`apps/web/components/exporter/export-modal.tsx:47`) | Three steps on one page: match columns, preview with problems, import. "Undo import" stays on the result for 24 hours. |
| About | 01.5 | Settings page | Product name, version, licence (AGPL-3.0) and the source code link. Branding cannot hide it. |

## 7. Responsive rules and the phone design

Breakpoints come from where content breaks, measured on the app's container.

| Width | What changes |
|---|---|
| 1000 px and more | Full layout: rail, sidebar, main; the route runs across; detail pages have a side column. |
| 640 to 999 px | The sidebar becomes an overlay as Plane does today (`apps/web/components/sidebar/resizable-sidebar.tsx:214`). The route runs down the page. Side columns move under the main column. Dashboard cards are half or full width. |
| Under 640 px | Phone layout, below. |

**Phone layout.** It is designed for one thumb and one task per screen. It is not the desktop layout squeezed.

- **Navigation.** The rail and sidebar are replaced by a `BottomTabBar` with at most four destinations: Requests, Approvals (only for people who have the rail item), My work, More. More opens the sidebar as a full-height sheet. The top bar holds the logo and product name, notifications and the person's avatar.
- **Targets and text.** Every tappable control in the portal, request detail and approvals is 44 px high with at least 8 px between neighbours. Body text is 14 px (Arabic 15 px); inputs are 16 px.
- **Portal home.** Question, search, the person's three most recent requests, then all request types. Requests that need an answer show their buttons in the card.
- **Request form.** One column. "What happens after you send" and "Who will be able to read this" are two collapsed rows above a `StickyActionBar` with Send request; Save draft is in the top bar menu. File upload offers the camera and the files of the phone.
- **Request detail.** Title, status sentence, the route running downward, answers as stacked label and value, conversation, then details. Actions sit in the sticky bar. The comment field opens as a bottom sheet with the keyboard.
- **My approvals.** A list of cards. A card opens the request full screen with a back button, and the three decision buttons in a sticky bar. Send back and Reject open the reason field in the same bar.
- **Queue, My work, dashboards.** Tables become cards; segmented controls scroll sideways; dashboard cards stack in one column, with charts keeping their table view.
- **Read-only on phones.** The request type builder, dashboard editing, the formula editor and Gantt editing need 768 px. Below that they show their content read-only with one line saying so. NFR-10 asks only that submitting a request works on a phone; approving and resolving do too.
- **Safe areas.** Sticky bars and the tab bar add the bottom safe-area inset. Sticky bars never cover a focused field: pages set `scroll-padding-bottom` to the bar's height.
- The page itself never scrolls sideways; a wide table scrolls inside its own frame.

## 8. Interaction states, keyboard and accessibility

### 8.1 States

| Element | Default | Hover | Focus (keyboard) | Pressed | Disabled | Loading | Error |
|---|---|---|---|---|---|---|---|
| Primary button | Accent fill, white text | Hover fill | 2 px accent-text ring, 2 px offset | Pressed fill | `bg-layer-disabled`, disabled text, reason in a tooltip or beside it | Spinner replaces the icon, label stays, width fixed | n/a |
| Secondary and danger-outline button | Control border | `bg-layer-1-hover` or danger-subtle | Same ring | One step darker | Same | Same | n/a |
| Field | Control border | Border one step darker | Ring; the border becomes accent text | n/a | Subtle fill, no ring | n/a | Danger border, an alert icon and the message under the field, tied with `aria-describedby` |
| Row or card that opens | Surface | `bg-layer-1` | Ring inside the row | `bg-layer-1-active` | n/a | Skeleton | n/a |
| Selected row | Accent-subtle fill, accent-subtle border, `aria-current` | n/a | Ring | n/a | n/a | n/a | n/a |
| Badge | Static; not interactive | n/a | n/a | n/a | n/a | n/a | n/a |

Feedback rules: a press shows its state within 100 ms; an action that takes more than 1 second shows a spinner in the control; lists and pages use skeletons, never a blank area; a success that is visible on screen gets no toast; a toast is used when the changed thing leaves the screen (an approved request, a taken request). Toasts are announced through a polite live region and stay 6 seconds.

### 8.2 Keyboard

- Tab order follows reading order: skip link, rail, sidebar, top bar, page title, page content, sticky bar. In Arabic the same order runs from the right.
- **Portal home:** the search field has focus on arrival on desktop. Down arrow moves into the results; Enter opens a type.
- **Request form:** fields in order, then Send request, then Save draft. After a failed send, focus moves to the error summary.
- **Request detail:** title, status, route (one stop per Tab, each read with its state), answers, conversation, comment box, actions.
- **My approvals:** Up and Down arrows move through the list and show the request; Tab moves into the detail and reaches the comment and the three buttons in visual order. After a decision, focus goes to the next request in the list. Send back and Reject move focus into the reason field; Escape returns to the three buttons. There is no single-key shortcut for a decision.
- **Queue:** arrow keys move between rows, Enter opens, T takes the focused request. Single-letter shortcuts follow Plane's existing shortcut setting and can be turned off.
- **Dialogs and drawers** trap focus, close on Escape and return focus to what opened them. Destructive dialogs put focus on Cancel.
- **Comboboxes, menus, tabs and segmented controls** follow the WAI-ARIA patterns as propel's Base UI parts implement them, with arrow keys reversed in right-to-left.
- **Dragging** always has a second way: sortable lists have "Move up" and "Move down" in the row menu; dashboard cards and Gantt bars have menu commands.

### 8.3 Accessibility checks for every new screen (NFR-11, WCAG 2.2 AA)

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

## 9. Coverage and review

### 9.1 Every feature and its screens

| FR | Screens |
|---|---|
| FR-01 Branding | Branding (6.10), Sign-in, About (6.20); applied in the shell, emails and PDFs |
| FR-02 People, managers, invitations | People and invitations (6.19) |
| FR-03 Groups and departments | Groups, Departments (6.20), Audience picker (6.7), Department settings |
| FR-04 Roles and access | Roles and grants (6.20), Access drawer (6.8), Overview and emergency access (6.9), "Who can read this" and Share with org admins (6.3), the admin-read switch (6.6), the not-found page |
| FR-05 Sign-in | Sign-in, Sign-in methods (6.20); emergency console, unchanged |
| FR-06 Audit log | Audit log (6.20) |
| FR-07 Arabic and right-to-left | Every screen; rules in 2.5 and 2.7; BilingualField in builders; Language and theme in Settings |
| FR-08 Custom fields | Custom field editor (6.12), field inputs in forms, lists and filters |
| FR-09 Work item types and forms | Request type builder (6.6); Work item types in project settings uses the same Form tab |
| FR-10 Filters and saved views | Nested filters and saved views (6.14); Plane's list, board, calendar, table and timeline |
| FR-11 Request portal | Portal home (6.1), Request form (6.2), Request detail (6.3) |
| FR-12 Approval chains | Approval tab (6.6), route (section 4), My approvals (6.4) |
| FR-13 Queue and lifecycle | Department queue (6.5), Request detail as resolver (6.3), working statuses in Department settings |
| FR-14 Notifications and approvals inbox | My approvals (6.4), Notifications (6.20), emails |
| FR-15 Time targets | Time targets tab (6.6), TimeTargetMeter in queue and detail, working hours in Department settings |
| FR-16 Stand-ins | Leave and stand-in (6.20), stand-in note and record wording (6.4, section 4) |
| FR-17 Automation | Automation rules (6.20) |
| FR-18 Help links and ratings | Help links tab, links above the form (6.2), rating (6.3) |
| FR-19 Formulas | Formula editor (6.13) |
| FR-20 Dashboards | Dashboard and card editor (6.15) |
| FR-21 Clients | Clients (6.20) |
| FR-22 Gantt | Gantt (6.17) |
| FR-23 PDF reports | PDF report builder (6.18) |
| FR-24 Templates and recurring tasks | Templates and recurring tasks (6.20), repeat on personal tasks (6.16) |
| FR-25 Time tracking | Timer, timesheet (6.20, 6.16), Time logged on request and task detail |
| FR-26 Workload | Workload (6.20) |
| FR-27 Budgets and health | Budgets and project health (6.20) |
| FR-28 CSV | CSV import and export (6.20) |
| FR-29 Personal tasks | My work and personal tasks (6.16) |
| FR-30 Email relay | Email relay (6.11) |

No feature is without an interface. Parts with no interface of their own include FR-03.6 (membership takes effect within a minute), FR-08.4 and NFR-03 (server checks), FR-19.5 and FR-19.7 (recalculation and the parser), FR-28.4 (safe export cells).

### 9.2 UX-law review of the five most used screens

| Law | Portal home | Request form | Request detail | My approvals | Department queue |
|---|---|---|---|---|---|
| Fitts: big and near | Search is the largest target and has focus | Send request is in a sticky bar on phones | Actions sit beside the title, or in the thumb zone | Approve is the largest button at the end edge; Reject is at the other edge | Take is in the row it acts on |
| Hick: few choices | One question, one field; types are filtered, not browsed | One page, sections, only questions that apply | At most two actions per role | Three decisions, one of them primary | Four views, one sort |
| Jakob: follow conventions | Plane's shell and list rows | Plain labelled fields, asterisk for required | Plane's detail page with a details column | The list-beside-detail pattern of mail apps | A sortable table like Plane's |
| Miller: chunk | Types grouped by department | Sections; long forms get a section list | Route, answers, conversation, details | One request at a time | One line per request, summary sentence above |
| Proximity and common region | A request's buttons are inside its card | Help sits under its field | The route is in one bordered panel | The decision bar is one region under the content | Time target sits at the row end, where the eye lands |
| Doherty: answer within 400 ms | Filtering is instant, in the browser | Draft saved shows a time; Send shows "Sending…" | Comment appears at once, marked "Sending" | Approve moves to the next request at once | Take updates the row at once |
| Prevent errors | Only types the person may submit are shown | Conditional questions; "who can read" before sending; double send is one request | Cancel request asks first | Reject and Send back need a reason and a named confirm; no row-level approve | A taken request cannot be taken twice |

## 10. Conflicts found in the requirements

1. **FR-13.1 calls Changes requested an exit, and FR-12.8 lets the requester edit and send again.** The interface treats it as a waiting state that belongs to the requester (orange), not as an end. If it should be an end, the "Edit and send again" button has no place.
2. **A decision is final (A-08, FR-12.12), and approvers must decide quickly.** A one-press Approve cannot be undone. The design does not add a confirmation to Approve, because that would slow every decision to prevent a rare one; it separates the buttons and requires a typed reason for the two harsher decisions. An undo window of a few seconds would need FR-12.12 to allow a decision to be withdrawn before it is stored.
3. **FR-01.4 lets an admin keep a colour that is hard to read, and NFR-11 requires readable text.** Kept colours appear only on bands without small text; buttons and links always use the readable shade (section 2.2). The admin's exact colour therefore does not reach every element.
4. **NFR-11 covers new screens only, and Plane's own field borders and dark accent button do not meet it.** New screens use a stronger border and the corrected accent, so they look slightly firmer than untouched Plane screens. Raising Plane's own borders would mean changing Plane's files.
5. **FR-07.2 says to mirror the layout, and the FR-07 edge case keeps Gantt time left to right.** Charts are not mentioned. The design keeps every plotted time axis left to right (section 2.7 rule 10). This needs a test with Arabic readers before M5.
6. **FR-04.8 counts can identify a person in a small department.** A count of 1 under "HR, Leave, older than 7 days" tells an admin more than a number. The design adds no finer breakdown and no dates, but the requirement as written still allows this.
7. **FR-04.11 needs the admin to name the item, and the overview may not show titles or people.** An admin can only open what they know by number, from the audit log or from being told. This is intended, but it means "find the request of the manager who left" is not possible from the overview alone; the deactivation dialog (FR-02.6) is where those numbers are listed.
8. **FR-20.6 lets each card add filters.** Cards on one page can then count different things. The design marks such cards with a "Filtered" chip that states the difference.
9. **FR-22 labels a dependency on a task the viewer cannot open "Private task", and the glossary lists "private task" as a wrong name for a personal task.** A reader could take the bar for someone's personal task, which never appears on a Gantt. The design labels it "Task you cannot open". FR-22's wording should follow, or the glossary should allow the phrase.

## 11. Where this differs from design.md

`design.md` was finished while this document was being written. Four points need one of the two documents to change. Each is a look-and-wording decision, so this document's choice is stated; the first two touch code that `design.md` plans.

1. **Applying the main colour.** `design.md` section 11.3 applies it with Plane's `applyCustomTheme`. That function does not guarantee contrast (section 2.2). This document replaces that one call with `applyBrand`; the fetch, caching and versioning in `design.md` stay as they are.
2. **When the colour warning appears.** `design.md` section 10 returns a warning "when contrast is below 4.5:1". The exact test here is the seed against the app background `#F2F2F3`, which also guarantees white text on the seed at 5.0 to 1 or more. `suggested_color` is the light fill from section 2.2.
3. **Arabic typeface.** `design.md` lists Noto Sans Arabic as the font to bundle. This document chooses IBM Plex Sans Arabic and keeps Noto Sans Arabic as the fallback (section 2.5). Both are under the Open Font License, so the choice changes one dependency line and no design.
4. **The Gantt placeholder label.** `design.md` builds the "Private task" placeholder as FR-22 words it. This document keeps the placeholder and changes only its label (section 10, conflict 9).

## 12. Not verified

- **Rendering.** Nothing was rendered in a browser while builds were running. Contrast was calculated; the mockup was checked by reading it and by running its drawing and colour functions in Node for both languages, both themes and every state. Layout at real sizes, Arabic line heights in 28 px controls, and focus rings need a visual pass.
- **Arabic typeface.** IBM Plex Sans Arabic is not installed here, so the mockup falls back to system fonts. Its vertical fit in Plane's controls, and correct letter joining in the PDF renderer named in `design.md` (ADR-011), must be shown by a test page in M1. Noto Sans Arabic is the fallback.
- **Arabic copy.** The Arabic in the mockup and in `voice.md` was written directly in Modern Standard Arabic, not translated, but has not been read by a native reviewer. FR-07.6 needs that review.
- **Icon glyphs.** Icon names in section 4 were taken from propel's export list; the shapes were not seen. `BlockingOutline` for Cancelled is the least certain.
- **CSS conversion for right-to-left.** Whether the conversion in `design.md` (ADR-009) respects `dir="ltr"` islands was not tested.
- **Agreement with `design.md`.** It was read in full only for the parts that touch the interface (sections 4, 10, 11.2, 11.3, 15). Section 11 lists the differences found. Others may exist.
