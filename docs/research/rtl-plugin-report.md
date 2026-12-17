# How the stylesheet mirrors for Arabic

Plane writes "left" and "right" in about 550 places. `packages/tailwind-config/orgdesk/logical-properties.js` runs after Tailwind and turns them into "start" and "end" in the built stylesheet, so Plane's components stay as they are. Measured on 17 December 2026 with Plane 1.5.2.

## What it changed

210 declarations in the web app's 332 kB of CSS. The file grows by 5 kB, and the rewrite itself takes less than a tenth of a second.

| Declaration                                              | Count | Becomes                                                |
| -------------------------------------------------------- | ----- | ------------------------------------------------------ |
| `left`, `right`                                          | 53    | `inset-inline-start`, `inset-inline-end`               |
| `padding-left`, `padding-right`                          | 42    | `padding-inline-start`, `padding-inline-end`           |
| `margin-left`, `margin-right`                            | 36    | `margin-inline-start`, `margin-inline-end`             |
| One corner of `border-radius`                            | 34    | `border-start-start-radius` and its three siblings     |
| Left or right border (width, style, colour or all three) | 33    | `border-inline-start…`, `border-inline-end…`           |
| `text-align`                                             | 7     | A variable that our stylesheet sets for each direction |
| `margin` and `padding` with four values                  | 3     | Two declarations, one per axis                         |
| `float`                                                  | 2     | `inline-start`                                         |

## What it leaves alone on purpose

- **`left: 50%` and `right: 50%`** (5 rules). Plane centres things with them, together with a sideways move that does not mirror. Mirroring only one of the two would push centred windows off the middle.
- **Rules for `[data-side=left]` and `[data-side=right]`** (2 rules). They describe the side on which a popup really opened.
- **Rules that name a direction**, such as Tailwind's `rtl:` classes.
- **`border-radius` with four values.** There are none today. The build prints a warning if one appears.

## What it cannot see

These need a look on the screen. TK-075 goes through them.

| What                                           | Where                                                                                                                                                                                                                                                                                         |
| ---------------------------------------------- | --------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| Panels that slide in sideways                  | `components/inbox/root.tsx:90`, `components/sidebar/resizable-sidebar.tsx:213, 263`, `components/pages/editor/editor-body.tsx:264`                                                                                                                                                            |
| Small sideways offsets                         | `app/(all)/create-workspace/page.tsx:66`, `app/(all)/invitations/page.tsx:116`, `packages/editor/src/extensions/custom-image/block.tsx:235`                                                                                                                                                   |
| Positions set by code, outside the Gantt chart | `app/(all)/[workspaceSlug]/(projects)/extended-sidebar-wrapper.tsx:55`, `components/issues/issue-detail/root.tsx:254`, `components/profile/sidebar.tsx:97`, `components/pages/navigation-pane/root.tsx:95`, `components/issues/issue-detail-widgets/sub-issues/issues-list/list-item.tsx:126` |
| The Gantt chart, which stays left to right     | `components/gantt-chart/**`: mark the timeline with `dir="ltr"`                                                                                                                                                                                                                               |
| Arrows and chevrons                            | 24 files                                                                                                                                                                                                                                                                                      |

## The English app

The build must leave English pages as they were. Screenshots of 71 pages and menus, light, dark and phone size, were compared before and after the change.

- 37 of the first 69 pairs are identical, pixel by pixel.
- The other pairs differ for reasons outside the stylesheet: times such as "2 hours ago", the row under the mouse in the sidebar, and pages photographed while they were still loading. Retaken pictures of the layouts, the phone pages, the dark list and the security page match, apart from the row under the mouse.
- For the calendar, the project's list, the cycles and the admin console the "before" pictures were blank or loading, so there is nothing to compare. Their "after" pictures look right.

No difference caused by the rewrite was found.

## The Arabic app

Looked at on 17 December 2026: home, work item table, preferences, "Your work" with the Personal tasks tab and its side panel, and the phone size.

- Sidebars, tables, tabs, menus, pills and the side panel mirror.
- **Fixed:** the line under the active tab stood under the wrong tab. A script measures its place from the left edge in both directions, so `left` with `var(--active-tab-left)` is now left alone.
- **Open, noted in TK-072:** the sidebar's title "Projects", "First day of the week" and the month names in dates are still English.
