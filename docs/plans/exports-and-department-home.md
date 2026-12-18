# Exports and department homes: tickets TK-431 to TK-437

Asked for by the owner on 2026-12-18: dashboards as PDF, lists and work item tables as Excel, and perhaps quick links or documents on a home for each department. The requirements are FR-20.18, FR-20.19, FR-28.5 to FR-28.8 and FR-39 in SRS 2.2; the design is in `design.md` sections 11.17 and 11.18 and `design-ui.md` sections 8.33 to 8.35.

**Numbers.** The highest ticket number in this repository was TK-430, so these start at TK-431. If the ticket vault already uses some of these numbers, renumber these and keep the order.

**Department home was confirmed** by the owner on 2026-12-18. All of this is built on `main`, which every change goes to from that day.

| Ticket | What | Requirement | Needs | Branch |
|---|---|---|---|---|
| TK-431 | PDF renderer in the live server | FR-20.12, FR-23 | nothing | `feat/tk-431-pdf-renderer` |
| TK-432 | A dashboard as PDF: the server address | FR-20.12, FR-20.18, FR-20.19 | TK-431; numbers from TK-301 | `feat/tk-432-dashboard-pdf` |
| TK-433 | "Export PDF" button for the dashboard page | FR-20.12, FR-20.19 | TK-432; mounted by TK-302 | `feat/tk-433-dashboard-pdf-button` |
| TK-434 | A list or view as Excel or CSV: the server address | FR-28.2, FR-28.4 to FR-28.8 | nothing | `feat/tk-434-excel-export` |
| TK-435 | "Export" in the work item headers | FR-28.2, FR-28.5, FR-28.7 | TK-434 | `feat/tk-435-export-menu` |
| TK-436 | Department home: the server | FR-39 | nothing | `feat/tk-436-department-home` |
| TK-437 | Department home: the page and the sidebar | FR-39 | TK-436 | `feat/tk-437-department-home-page` |

## TK-431: PDF renderer in the live server

`POST /live/od/pdf-render` takes the report model of `design.md` 11.17 and answers a PDF. Only the API may call it (the live server's shared secret).

- Code in `apps/live/src/orgdesk/pdf/`: the model's types and a check of its shape, the document (header with logo, name and colour; title, subtitle, meta lines and notes; rows of widgets; page numbers), one component per body kind, and the controller. Patch L1 adds the controller to `apps/live/src/controllers/index.ts`; patch L3 copies the fonts next to the bundle in `apps/live/tsdown.config.ts`.
- Fonts: Inter (from `@fontsource/inter`) and IBM Plex Sans Arabic in 400, 500 and 600, with the Open Font License. Plex Arabic is the web's file made TrueType, Arabic letters only, in `apps/live/src/orgdesk/pdf/fonts/`. Arabic text uses Plex Arabic, Latin text Inter; the direction comes from the model.
- Pages: a band that does not fit starts a new page; a widget that may be taller than a page gets a band of its own and continues on the next pages.
- Charts: bar, line and pie as `Svg` shapes with the value written beside each bar, point and slice; colours from the brand colour, never the only way to tell series apart.
- Limits: `413 too_large` (body over 2 MB, more than 40 widgets or 200 table rows in all); `422 invalid_model` naming the first problem; `401` without the secret; `500 render_failed`; `503 too_slow` after 20 seconds. Renders run one at a time in the live server's process.
- **Done when:** unit tests render a model of every body kind in English and in Arabic, A4 and Letter, both orientations, and the text read back from the PDF holds the words of the model in the right order; a model with an unknown kind is refused; the type check and the live server's tests pass.

## TK-432: A dashboard as PDF, the server address

`GET /api/od/dashboards/{id}/pdf/?size=&orientation=&filters=` in `orgdesk/ins/`.

- `ins/dashboard_pdf.py`: builds the report model for one viewer: brand from `core.branding`, translated labels from `locale/{en,ar}/dashboards_pdf.json`, rows from the cards' layout (sorted by `y`, then `x`, banded by overlapping rows), and for each card a body. `register_card_data(fn)` lets TK-301 give the widget results in the shape of `POST …/cards/{card}/data`; until then text cards are drawn and others say that their numbers are not available yet. Conversion of a result to a body per kind: number, progress, bar, line, pie, table (first 50 rows, `more`, and 200 rows for all tables together), message for `error`. Charts keep 60 groups and pies 11 slices and "Other". The filters show as a count of conditions.
- `ins/views_dashboard_pdf.py` and a route in `ins/routes/`: access as viewing the dashboard (404 as the dashboard otherwise), `422 invalid` naming a wrong size or orientation, calls the live server with a 30-second limit, `502 pdf_unavailable` when it fails, audit `dashboard.exported` with the size and orientation.
- **Done when:** contract tests with the live call replaced: the model for an owner and for a viewer through an audience, the 404 for someone else, a text card's words, a card's note when its result has a scope notice, Arabic labels and direction, the audit row. Every model the tests build is rendered once by hand with the real renderer. The canary sweep stands in for the live server with the model, and section 10 has the address.

## TK-433: "Export PDF" button

`apps/web/orgdesk/dashboards/export-pdf/`: the button with its menu (A4 or Letter, landscape or portrait, kept in local storage), the service that fetches the file and starts the download, the busy state and the error toast. Words in a catalogue of its own, `dashboard-pdf`, in English and Arabic.

- It is not mounted yet: the dashboard page is TK-302. Until then the grid test page has a box for a dashboard's ID and shows the button beside it, so it can be tried.
- **Done when:** the type check passes and the button downloads a file from the test page against a local server.

## TK-434: A list or view as Excel or CSV, the server address

`POST /api/od/exports/work-items/` in `orgdesk/items/`.

- `items/exports.py`: the queryset as Plane's list builds it (project, cycle, module, project view or workspace view; guest rule; no request queues), the same filters (`ComplexFilterBackend` and `issue_filters`) and order (`order_issue_queryset`) on `params`, the count check (`422 too_many_rows` above 20,000), the columns (display properties and `customproperty_<id>`), the values in the person's language, custom values from `items.item_values.read_for`, and the writers: openpyxl write-only for `xlsx` (dates as dates, numbers as numbers, frozen header, auto filter, widths, right to left in Arabic), UTF-8 with a byte-order mark for `csv`. Every text cell through Plane's `sanitize_csv_value`.
- `items/views/exports.py` and a route: needs the person to be able to read the project (or the projects of a workspace view), audit `export.requested` with the place, the format and the number of rows.
- No new dependency: openpyxl 3.1.2 is in `apps/api/uv.lock` already.
- **Done when:** contract tests: the rows and order of a filtered list equal those of Plane's list endpoint with the same query; a guest gets only what they created; a custom field limited to a role is not a column for someone outside it; a cell `=HYPERLINK(…)` comes out as text; dates and numbers have their types; the Arabic sheet is right to left with Arabic headers; 20,001 rows are refused with the count; CSV opens with the byte-order mark; the audit row. Canary fixture and section 10 updated.

## TK-435: "Export" in the work item headers

`apps/web/orgdesk/exports/`: the button with the menu "Excel (.xlsx)" and "CSV", the service, and the query helpers. The button reads the list's query from Plane's issue store of the page's kind (`issuesFilter.getFilterParams`, without paging or grouping) and the switched-on display properties. Patch W29 mounts it in `apps/web/components/issues/header.tsx`, which the project's work item page renders, and WX1 to WX4 in the cycle, module, project view and workspace view headers. Words in the `exports` catalogue.

- **Done when:** the type check passes; by hand on the local app, the file of a filtered, sorted list has the same rows in the same order as the screen, in the list, table and board layouts, in a cycle, a module, a project view and a workspace view, in English and Arabic.

## TK-436: Department home, the server

The three tables of 11.18 with their migration, `org/department_home.py` (read for a person, replace for a manager), the view and route `departments/{id}/home/` with `GET` and `PUT`, audit `department.home_changed`.

- **Done when:** contract tests: who sees the page (member, requester, someone outside); pins filtered per reader (public page in a project the reader can read, private page of the owner, archived page, page outside the department); `PUT` refused without `dept.settings.manage`; links only `https`, at most 12; `422 invalid_pin`; canary marker in a private pinned page not leaked.

## TK-437: Department home, the page and the sidebar (after TK-436)

`apps/web/orgdesk/departments/home/` with the route `/:slug/departments/:code` in `app/(orgdesk)/routes.ts`; the department row in our sidebar opens it by its name; the sections and editing of `design-ui.md` 8.35. The texts are in the `department-home` catalogue.

- **Done when:** the type check passes; by hand: a member, a requester and a manager each see what 11.18 says; editing saves; Arabic mirrors; a phone width works.
