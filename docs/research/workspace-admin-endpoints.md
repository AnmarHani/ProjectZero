# Where Plane asks for a workspace admin

Nobody has workspace role 20 any more: guard G1 refuses it, and `org/projector.py` gives everyone 15. This table lists every place in Plane 1.5.2 that tests for it and what we do there. Read on 17 December 2026 from every role test in `plane/app`, `plane/license`, `plane/bgtasks`, `plane/authentication` and `plane/db`.

| Outcome | Meaning |
| --- | --- |
| **Ours** | Our view answers the address, in `org/views/plane_workspace.py`. A change needs `org.settings.manage`, without it the answer is 403 |
| **Closed** | Not needed. The gate answers 404: the address is in `org/gate/disabled.py`, or our view does not offer the method |
| **TK-…** | That ticket answers the same address |
| **No loss** | The test only gives an admin more, or hides less from them. Members and project managers keep all they need, so nothing changes |

`W` is `api/workspaces/{slug}/`, `P` is `W projects/{id}/`, `A` is `api/assets/v2/workspaces/{slug}/`. Files are in `apps/api/plane/app/views/` unless they start with `plane/`.

## Who may call it

| Route | File and line | Outcome | Why |
| --- | --- | --- | --- |
| `PATCH W` | `workspace/base.py:57, 157` | **Ours** | Name and time zone. The time zone is saved in the organization settings too, the slug stays |
| `DELETE W`, `PUT W` | `workspace/base.py:57, 168` | **Closed** | There is one workspace, and it holds everything |
| `PATCH W views/{id}/` | `view/base.py:93` | **Ours** | The owner still needs nothing. Plane lets nobody else edit, not even an admin |
| `DELETE W views/{id}/` | `view/base.py:149, 153` | **Ours** | As above. A private view of someone else is 404 |
| `POST A` with a logo | `asset/v2.py:444` | **Ours** | Plane's "General" page uploads it here. Other files are left to Plane |
| `PATCH`, `DELETE A {file}/` of a logo | `asset/v2.py:58` | **Ours** | Second step of the upload, and removing it |
| `POST A restore/{file}/` of a logo | `asset/v2.py:58, 651` | **No loss** | Stays refused. Only the text editor calls it, never for a logo |
| `GET W draft-issues/{id}/` | `workspace/draft.py:223` | **Closed** | Plane looks for the author in the wrong table, so even they are refused. No page calls it |
| `DELETE W draft-issues/{id}/` | `workspace/draft.py:236` | **No loss** | The author may |
| `PATCH`, `DELETE W stickies/{id}/` | `workspace/sticky.py:54, 58` | **No loss** | The author may, an admin never could |
| `PATCH`, `DELETE W members/{id}/` | `workspace/member.py:96, 141, 159` | **Ours** | Asks for `org.people.manage`. `PATCH` changes the manager and never the role, `DELETE` refers to deactivation |
| `POST W members/leave/` | `workspace/member.py:196` | **Closed** | People are removed by a manager |
| `GET`, `POST W invitations/`, `PATCH`, `DELETE W invitations/{id}/` | `workspace/invite.py:43, 80, 162, 174` | **Ours** | Asks for `org.people.manage`. `PATCH` is closed, because an invitation has no role |
| `GET W invitations/` | `workspace/invite.py:55` | **Ours** | Nobody is sent the link: it is shown once, in the answer to `POST` |
| `W webhooks/`, `W webhooks/{id}/` | `webhook/base.py:21, 41, 81, 107` | **Closed** | They send content of every project to other servers |
| `POST W webhooks/{id}/regenerate/` | `webhook/base.py:115` | **Closed** | As above |
| `GET W webhook-logs/{id}/` | `webhook/base.py:125` | **Closed** | As above |
| `W workspace-themes/` | `workspace/base.py:326` | **Closed** | No page calls it. Plane's class also lets in role 15 |
| `W analytic-view/` | `analytic/base.py:184` | **Closed** | As above |

## Powers over projects

Design 6.3 names four: every project in lists, joining a secret one, settings and deletion without membership, and webhooks. The gate also answers 404 on every route of a project to people who are not in it, before Plane's code runs.

| Route | File and line | Outcome | Why |
| --- | --- | --- | --- |
| `GET W projects/details/` | `project/base.py:106, 117` | **No loss** | Lists the person's own projects. Every project is secret (G2) |
| `GET W projects/` | `project/base.py:200, 211` | **No loss** | As above |
| `POST W projects/` | `project/base.py:258, 267` | **TK-037** | Asks for role 15, not 20. Will need `org.project.create` |
| `PATCH W projects/{id}/` | `project/base.py:317` | **No loss** | The project manager has role 20 in the project. The branch for workspace admins is never taken |
| `DELETE W projects/{id}/` | `project/base.py:385` | **No loss** | As above |
| `POST api/users/me/workspaces/{slug}/projects/invitations/` | `project/invite.py:155` | **Closed** | Joining by oneself |
| `POST P invitations/` | `project/invite.py:82` | **Closed** | People join through grants |
| `POST P members/` | `project/member.py:83` | **TK-037** | The test compares the role with the workspace role |
| `PATCH P members/{id}/` | `project/member.py:241` | **TK-037** | Only an admin may change their own role |
| Every project route that uses `allow_permission` | `plane/app/permissions/base.py:86` | **No loss** | A workspace admin who is in the project counts as its admin. Project managers pass the test before |
| `P issue-labels/` | `plane/app/permissions/project.py:26, 47` | **No loss** | As above |
| `ProjectArchiveUnarchivePermission`, `ProjectAdminPermission` | `plane/app/permissions/project.py:92, 186` | **Closed** | Used only by `api/v1/` |
| `PATCH P inbox-issues/{id}/` | `intake/base.py:355` | **No loss** | Project managers accept and decline |
| `POST W draft-issues/`, `PATCH W draft-issues/{id}/`, `POST W draft-to-issue/{id}/` | `workspace/draft.py:61` | **No loss** | Needs level 15 in the project |
| `POST A`, `PATCH`, `DELETE A {file}/`, `POST A restore/{file}/` in a project | `asset/v2.py:70` | **No loss** | Project managers change the cover, members their files |

## What an admin sees

| Route | File and line | Outcome | Why |
| --- | --- | --- | --- |
| `GET W project-stats/` | `analytic/base.py:436` | **No loss** | Stays open: the "Overview" tab of Analytics calls it, and without an admin it counts only the person's own projects |
| `GET W estimates/` | `workspace/estimate.py:34` | **No loss** | Those of the person's own projects |
| `GET W advance-analytics/` | `analytic/advance.py:82` | **No loss** | Says 0 admins, unless projects are chosen: then it counts their managers |

## Places that write role 20

G1 stops each of these with an error.

| Where | File and line | Outcome | Why |
| --- | --- | --- | --- |
| `POST api/workspaces/` | `workspace/base.py:125` | **Closed** | One workspace, made by `od_bootstrap` |
| `POST api/instances/workspaces/` | `plane/license/api/views/workspace.py:93` | **Closed** | As above |
| Task `workspace_seed` | `plane/bgtasks/workspace_seed_task.py:536` | **Closed** | Started only by the address above |
| `POST W invitations/{id}/join/`, `POST api/users/me/workspaces/invitations/` | `workspace/invite.py:245, 326` | **Closed** | People come in through our sign-in step |
| Sign-in with an accepted invitation | `plane/authentication/utils/workspace_project_join.py:47` | **Ours** | Never called (P2). Our sign-in step writes role 15, whatever an old invitation says |
| `DELETE api/users/me/` | `user/base.py:317` | **Closed** | Looks for another admin before an account goes |
| Command `create_dummy_data` | `plane/db/management/commands/create_dummy_data.py:39` | **Closed** | For Plane's developers. Not used here |
| `api/v1/…`, `api/public/…` | `plane/api/`, `plane/space/` | **Closed** | Both prefixes are closed as a whole |

## Buttons the browser hides

Plane's web app asks for the same role, so these stay hidden or grey although the server would answer. They need `useAccess()` from `apps/web/orgdesk/store/use-access.ts`. Files are in `apps/web/`.

| File and line | What is missing | Ticket |
| --- | --- | --- |
| `components/workspace/settings/workspace-details.tsx:123` | Name and logo on "General" | TK-058 |
| `components/workspace/views/quick-action.tsx:45` | Deleting someone else's view of all work items | None yet |
| `components/workspace/settings/member-columns.tsx:123`, `useMemberColumns.tsx:35`, `invitations-list-item.tsx:57`, `app/(all)/[workspaceSlug]/(settings)/settings/(workspace)/members/page.tsx:49` | Inviting and editing people | TK-043 |
| `components/workspace/sidebar/dropdown-item.tsx:93` | Link to the members page | None yet |
| `components/workspace/sidebar/workspace-menu-header.tsx:37` | Link to the settings | None yet |
| `components/home/widgets/empty-states/no-projects.tsx:47` | "Invite" and "Configure" on an empty Home | None yet |
