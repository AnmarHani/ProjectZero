# Text that is still English on an Arabic page

What `scripts/orgdesk/collect_text_nodes.py` still finds in `apps/web/components` and `apps/web/app` after TK-072 and TK-073 (17 December 2026). These are screens of later milestones. Each later ticket clears the folders it works in and runs

```bash
python3 scripts/orgdesk/collect_text_nodes.py --check <its folders>
```

A count is the number of places, not of words. A few are pieces of code that the script takes for text, and names of icons.

## Seen by people

699 places. Paths start in `apps/web/`.

| Folder                                                                                           | Texts | Note                                                                                                                         |
| ------------------------------------------------------------------------------------------------ | ----: | ---------------------------------------------------------------------------------------------------------------------------- |
| `app/(all)/[workspaceSlug]/(projects)`                                                           |     1 |                                                                                                                              |
| `app/(all)/[workspaceSlug]/(projects)/browse/[workItem]`                                         |     1 | the breadcrumb "Work Items": `t("od-screens:work_items.crumb")` fits                                                         |
| `app/(all)/[workspaceSlug]/(projects)/profile/[userId]/activity`                                 |     1 | the title of the tab                                                                                                         |
| `app/(all)/[workspaceSlug]/(projects)/projects/(detail)/[projectId]/archives`                    |     7 |                                                                                                                              |
| `app/(all)/[workspaceSlug]/(projects)/projects/(detail)/[projectId]/archives/issues/(detail)`    |     2 |                                                                                                                              |
| `app/(all)/[workspaceSlug]/(projects)/projects/(detail)/[projectId]/cycles/(detail)`             |     7 |                                                                                                                              |
| `app/(all)/[workspaceSlug]/(projects)/projects/(detail)/[projectId]/cycles/(detail)/[cycleId]`   |     3 |                                                                                                                              |
| `app/(all)/[workspaceSlug]/(projects)/projects/(detail)/[projectId]/cycles/(list)`               |     5 |                                                                                                                              |
| `app/(all)/[workspaceSlug]/(projects)/projects/(detail)/[projectId]/modules/(detail)`            |    13 |                                                                                                                              |
| `app/(all)/[workspaceSlug]/(projects)/projects/(detail)/[projectId]/modules/(detail)/[moduleId]` |     3 |                                                                                                                              |
| `app/(all)/[workspaceSlug]/(projects)/projects/(detail)/[projectId]/modules/(list)`              |     2 |                                                                                                                              |
| `app/(all)/[workspaceSlug]/(projects)/projects/(detail)/[projectId]/pages/(detail)`              |     1 |                                                                                                                              |
| `app/(all)/[workspaceSlug]/(projects)/projects/(detail)/[projectId]/pages/(detail)/[pageId]`     |     5 |                                                                                                                              |
| `app/(all)/[workspaceSlug]/(projects)/projects/(detail)/[projectId]/pages/(list)`                |     4 |                                                                                                                              |
| `app/(all)/[workspaceSlug]/(projects)/projects/(detail)/[projectId]/views/(detail)/[viewId]`     |     7 |                                                                                                                              |
| `app/(all)/[workspaceSlug]/(projects)/projects/(detail)/[projectId]/views/(list)`                |     5 |                                                                                                                              |
| `app/(all)/[workspaceSlug]/(projects)/stickies`                                                  |     3 |                                                                                                                              |
| `app/(all)/[workspaceSlug]/(projects)/workspace-views`                                           |     3 |                                                                                                                              |
| `app/(all)/[workspaceSlug]/(projects)/workspace-views/[globalViewId]`                            |     1 |                                                                                                                              |
| `components/analytics/select`                                                                    |     6 |                                                                                                                              |
| `components/analytics/work-items`                                                                |     5 |                                                                                                                              |
| `components/analytics/work-items/modal`                                                          |     1 |                                                                                                                              |
| `components/archives`                                                                            |     3 |                                                                                                                              |
| `components/base-layouts`                                                                        |     3 |                                                                                                                              |
| `components/base-layouts/gantt`                                                                  |     2 |                                                                                                                              |
| `components/common`                                                                              |     9 | `latest-feature-block.tsx` is an advertisement nobody sees                                                                   |
| `components/common/activity`                                                                     |    33 | the activity of a project                                                                                                    |
| `components/core`                                                                                |    86 | `activity.tsx`: the sentences of the activity feed                                                                           |
| `components/core/modals`                                                                         |    31 |                                                                                                                              |
| `components/core/multiple-select`                                                                |     2 |                                                                                                                              |
| `components/core/sidebar`                                                                        |     5 |                                                                                                                              |
| `components/cycles`                                                                              |     8 |                                                                                                                              |
| `components/cycles/active-cycle`                                                                 |    11 |                                                                                                                              |
| `components/cycles/analytics-sidebar`                                                            |     4 |                                                                                                                              |
| `components/cycles/archived-cycles`                                                              |     3 |                                                                                                                              |
| `components/cycles/dropdowns`                                                                    |     1 |                                                                                                                              |
| `components/cycles/dropdowns/filters`                                                            |     3 |                                                                                                                              |
| `components/cycles/list`                                                                         |     1 |                                                                                                                              |
| `components/dropdowns/member`                                                                    |     1 |                                                                                                                              |
| `components/editor/embeds/mentions`                                                              |     2 | `ROLE`: take `ROLE_DETAILS` with its key                                                                                     |
| `components/editor/lite-text`                                                                    |     3 |                                                                                                                              |
| `components/editor/sticky-editor`                                                                |    14 |                                                                                                                              |
| `components/gantt-chart/chart/views`                                                             |     2 |                                                                                                                              |
| `components/gantt-chart/data`                                                                    |     4 |                                                                                                                              |
| `components/gantt-chart/sidebar/issues`                                                          |     1 |                                                                                                                              |
| `components/gantt-chart/sidebar/modules`                                                         |     1 |                                                                                                                              |
| `components/gantt-chart/views`                                                                   |     1 |                                                                                                                              |
| `components/global`                                                                              |     1 |                                                                                                                              |
| `components/icons`                                                                               |     1 |                                                                                                                              |
| `components/icons/attachment`                                                                    |    18 | names of pictures                                                                                                            |
| `components/inbox/content`                                                                       |    22 |                                                                                                                              |
| `components/inbox/inbox-filter`                                                                  |     1 |                                                                                                                              |
| `components/inbox/inbox-filter/applied-filters`                                                  |     7 |                                                                                                                              |
| `components/inbox/inbox-filter/filters`                                                          |     9 |                                                                                                                              |
| `components/inbox/modals`                                                                        |     3 |                                                                                                                              |
| `components/inbox/modals/create-modal`                                                           |     9 |                                                                                                                              |
| `components/inbox/sidebar`                                                                       |     3 |                                                                                                                              |
| `components/instance`                                                                            |     8 | the page for a server that does not answer, and Plane's first-run page                                                       |
| `components/issues`                                                                              |    16 |                                                                                                                              |
| `components/issues/attachment`                                                                   |    10 |                                                                                                                              |
| `components/issues/issue-detail`                                                                 |     5 |                                                                                                                              |
| `components/issues/issue-detail-widgets/relations`                                               |     2 |                                                                                                                              |
| `components/issues/issue-detail/issue-activity/activity/actions`                                 |    36 | the activity feed of a work item, glued from pieces: make whole sentences of it, as `orgdesk/notices/item-sentence.tsx` does |
| `components/issues/issue-detail/issue-activity/activity/actions/helpers`                         |    11 |                                                                                                                              |
| `components/issues/issue-detail/links`                                                           |     4 |                                                                                                                              |
| `components/issues/issue-detail/parent`                                                          |     2 |                                                                                                                              |
| `components/issues/issue-layouts`                                                                |     5 |                                                                                                                              |
| `components/issues/issue-layouts/calendar`                                                       |     1 |                                                                                                                              |
| `components/issues/issue-layouts/empty-states`                                                   |     6 |                                                                                                                              |
| `components/issues/issue-layouts/filters/header/display-filters`                                 |     1 |                                                                                                                              |
| `components/issues/issue-layouts/filters/header/filters`                                         |    11 |                                                                                                                              |
| `components/issues/issue-layouts/filters/header/helpers`                                         |     1 |                                                                                                                              |
| `components/issues/issue-layouts/kanban`                                                         |     1 |                                                                                                                              |
| `components/issues/issue-layouts/kanban/headers`                                                 |     2 |                                                                                                                              |
| `components/issues/issue-layouts/list`                                                           |     2 |                                                                                                                              |
| `components/issues/issue-layouts/list/headers`                                                   |     2 |                                                                                                                              |
| `components/issues/issue-layouts/quick-action-dropdowns`                                         |     3 |                                                                                                                              |
| `components/issues/issue-layouts/quick-add`                                                      |     1 |                                                                                                                              |
| `components/issues/issue-layouts/roots`                                                          |     3 |                                                                                                                              |
| `components/issues/issue-layouts/spreadsheet`                                                    |     3 |                                                                                                                              |
| `components/issues/issue-layouts/spreadsheet/columns`                                            |     5 |                                                                                                                              |
| `components/issues/peek-overview`                                                                |     2 |                                                                                                                              |
| `components/modules`                                                                             |     9 |                                                                                                                              |
| `components/modules/analytics-sidebar`                                                           |     2 |                                                                                                                              |
| `components/modules/applied-filters`                                                             |     3 |                                                                                                                              |
| `components/modules/archived-modules`                                                            |     2 |                                                                                                                              |
| `components/modules/dropdowns/filters`                                                           |     6 |                                                                                                                              |
| `components/modules/gantt-chart`                                                                 |     2 |                                                                                                                              |
| `components/modules/links`                                                                       |    15 |                                                                                                                              |
| `components/modules/select`                                                                      |     1 |                                                                                                                              |
| `components/modules/sidebar-select`                                                              |     1 |                                                                                                                              |
| `components/pages/dropdowns`                                                                     |    11 |                                                                                                                              |
| `components/pages/editor/header`                                                                 |     1 |                                                                                                                              |
| `components/pages/editor/toolbar`                                                                |    13 |                                                                                                                              |
| `components/pages/header`                                                                        |    16 |                                                                                                                              |
| `components/pages/list`                                                                          |    11 |                                                                                                                              |
| `components/pages/list/filters`                                                                  |     1 |                                                                                                                              |
| `components/pages/modals`                                                                        |    24 |                                                                                                                              |
| `components/pages/navigation-pane/tab-panels/info`                                               |     1 |                                                                                                                              |
| `components/profile`                                                                             |     5 | the side column of Your work                                                                                                 |
| `components/profile/activity`                                                                    |     5 |                                                                                                                              |
| `components/profile/overview`                                                                    |     7 |                                                                                                                              |
| `components/readonly`                                                                            |     2 |                                                                                                                              |
| `components/relations`                                                                           |     4 |                                                                                                                              |
| `components/rich-filters/add-filters`                                                            |     1 |                                                                                                                              |
| `components/rich-filters/filter-value-input`                                                     |     1 |                                                                                                                              |
| `components/rich-filters/filter-value-input/select`                                              |     2 |                                                                                                                              |
| `components/stickies`                                                                            |     2 |                                                                                                                              |
| `components/ui/loader`                                                                           |     1 |                                                                                                                              |
| `components/ui/loader/settings`                                                                  |     1 |                                                                                                                              |
| `components/views`                                                                               |     1 |                                                                                                                              |
| `components/views/filters`                                                                       |     1 |                                                                                                                              |
| `components/work-item-filters/filters-hoc`                                                       |     2 |                                                                                                                              |
| `components/workspace`                                                                           |     4 | removal of a member, replaced by our People page                                                                             |
| `components/workspace/invite-modal`                                                              |     2 | `ROLE`: the same                                                                                                             |
| `components/workspace/views`                                                                     |     2 |                                                                                                                              |

## In the code, seen by nobody

387 places. They need no translation as long as that stays so.

| Folder                                               | Texts | Why                                |
| ---------------------------------------------------- | ----: | ---------------------------------- |
| `app/(all)/[workspaceSlug]/(projects)/active-cycles` |     1 | an offer of a paid plan            |
| `components/active-cycles`                           |    12 | an offer of a paid plan            |
| `components/api-token`                               |     3 | the page is not offered            |
| `components/api-token/modal`                         |    14 | the page is not offered            |
| `components/global/product-updates`                  |     3 | nothing imports it                 |
| `components/integration`                             |     8 | the integrations page has no route |
| `components/integration/github`                      |     2 | the same                           |
| `components/license/modal`                           |     5 | paid plans                         |
| `components/license/modal/card`                      |    12 | paid plans                         |
| `components/onboarding`                              |    45 | nothing imports it                 |
| `components/onboarding/steps/profile`                |    19 | nothing imports it                 |
| `components/onboarding/steps/role`                   |    13 | nothing imports it                 |
| `components/onboarding/steps/team`                   |     8 | nothing imports it                 |
| `components/onboarding/steps/usecase`                |     7 | nothing imports it                 |
| `components/onboarding/steps/workspace`              |    11 | nothing imports it                 |
| `components/onboarding/tour`                         |    26 | nothing imports it                 |
| `components/workspace/billing`                       |     3 | paid plans                         |
| `components/workspace/billing/comparison`            |   195 | paid plans                         |

## In the shared packages

The script reads these too when it is given the folder. `packages/blocks` is done: its words pass through `literal()`.

| Place                                                  | What                                                                                                                                                                                     |
| ------------------------------------------------------ | ---------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| `packages/editor/src`                                  | The toolbar, the "/" menu, tables, pictures, links and callouts of the editor: about 130 places. The package has no access to our namespaces; `literal()` or keys of Plane's are the way |
| `packages/utils/src/work-item-filters/configs/filters` | Names of the filters in the filter row: 15 places (TK-209 works there)                                                                                                                   |
| `packages/constants/src`                               | `dashboard.ts`, `analytics/`, `issue/`, `estimates.ts`, `calendar.ts`: labels without a key. Several entries have an `i18n_…` twin that the screens already use                          |
| `packages/utils/src/validation.ts`                     | Done where the personal settings show it. The messages are in the literal catalogue, so a form only has to pass them through `translateLiteral()`                                        |
| `@makeplane/propel`                                    | Words for screen readers inside the calendar ("Go to the Next Month") and the pop-up area ("Notifications"). They come with the library                                                  |
| Emoji picker                                           | The names of single emoji. The data has no Arabic; the headings are translated                                                                                                           |

## Known and kept

Some of Plane's English sentences are faulty, for example "Are you sure you want to remove member- Omar?". TK-072 and TK-073 moved them as they were; the Arabic says what is meant. TK-076 reviews our own text, not Plane's.
