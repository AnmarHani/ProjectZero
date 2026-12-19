---
name: fr-04-access
description: "Roles and access"
project: ClickUp
type: spec
status: validated
priority: must
requires: [FR-02, FR-03, FR-36]
---

# FR-04: Roles and access

**Story:** As an org admin, I want one clear rule for access, so that I can always tell who can do what and why.

Rewritten in SRS 2.0. The rule in one sentence: **somebody has a role on a place, and the role holds for everything inside that place.** The owner's paper is [structure.md](../plans/structure.md); the picture is screen 2 of [structure.html](../mockups/structure.html).

## Acceptance criteria

- **FR-04.1** Access shall come from grants: an audience, a role, and a place. A place is the organization, a department, a folder, a project or list, or a request type or issue type.
- **FR-04.2** The system shall provide the roles Requester, Reader, Editor, Resolver, Maintainer, Manager and Admin, with the meaning of the table below, and the same roles shall be usable on every kind of place.
- **FR-04.3** The system shall let org admins create custom roles from a list of permissions.
- **FR-04.4** A person's access shall be the sum of their grants. There shall be no deny rules and no switch that makes a place private.
- **FR-04.5** The system shall show, for any person and place, which grants give them access and on which place each was given.
- **FR-04.6** The content of a request shall be visible only to its requester, the person who submitted it, the approvers of its steps, stand-ins, resolvers, managers, and Readers who were given the role on that very request type. Reading a department or a folder shall never open a request.
- **FR-04.7** The Admin role shall allow running the system (people, roles, departments, teams, branding, sign-in, email, audit log) and shall not by itself allow reading requests or project tasks.
- **FR-04.8** The system shall give org admins an overview with the number of requests by department, request type, status and age, and the name, manager and task counts of every project. The overview shall never show titles, answers, comments, files or the people involved in a request.
- **FR-04.9** Each request type shall have a switch "Org admins can read these requests", off by default, controlled by the department's managers. Turning it on shall affect new requests only.
- **FR-04.10** The system shall let a requester or a manager share a single request with org admins.
- **FR-04.11** IF an org admin must open content they have no access to, THEN the system shall require a written reason, limit the access to that item for 24 hours, record it in the audit log, and notify the department's or project's managers.
- **FR-04.12** WHEN an org admin gives themselves access, directly or through a team, department or role, the system shall notify the managers of the place affected.
- **FR-04.13** IF a person may not see an item, THEN the system shall not reveal it in lists, search, counts, notifications, exports, files or links. The exceptions are the org admin overview (FR-04.8), audit entries (FR-06.3), "Other work" hours (FR-26.5) and "Private task" dependencies (FR-22). Each shows only what its own requirement names.
- **FR-04.14** A person shall not be able to give anyone, by a grant or by membership, permissions they do not hold in that place. Org admins are the exception, and FR-04.12 then applies. Moving a place is the second exception, with the safeguards of FR-36.10.
- **FR-04.15** A role given on a place shall hold in every place inside it, including places that are added later.
- **FR-04.16** The members of a department shall be Readers of its projects and lists, by a grant that the department's managers can change or remove.
- **FR-04.17** Every place shall have one window "People and roles" that shows who has which role there and where each comes from: given here, from a place above, the department's default, or a step of the approval. A role that comes from above shall be changed above.
- **FR-04.18** The system shall not let Resolver, Maintainer or Manager, or a custom role with their permissions, be given on the organization. Admin shall be given to named people only.
- **FR-04.19** Approver shall not be given by hand. A person or team becomes an approver of a request type by being chosen in one of its steps (FR-12), and "People and roles" of the type shall show it with the step.
- **FR-04.20** WHEN a person creates a project or a list, the system shall make them its Manager. Creating a folder or a request type shall give the creator nothing more than they hold.
- **FR-04.21** A Reader shall be able to comment, and shall not be able to change anything else.
- **FR-04.22** WHEN an existing system changes to these rules, the system shall compare what every person could open before and after, and shall not make the change if anybody would be able to open a request, or a project, that they could not open before.
- **FR-04.23** The organization shall have **exactly one `Owner`** (named active person only, enforced by the database). Only the `Owner` shall hold `org.admins.manage` to grant or revoke the `Admin` role. An `Admin` shall manage the rest of the organization (people, departments, teams, roles, settings, branding, sign-in, email, AI, audit log) and shall keep the privacy wall of FR-04.7 (no default read access to private requests or project tasks). The `Owner` shall be able to transfer ownership to another active person in one atomic transaction with explicit confirmation, audit logging, and notices to both people and org admins; the outgoing `Owner` becomes an `Admin` so nobody is locked out, and a server-side CLI command (`od_transfer_owner <email>`) provides break-glass recovery. _(Added in SRS 2.5.)_

## What each role can do

| Role           | In a project or list                                                                                                                                                                                                                                | On a request type or issue type                                                    | Given on a department or folder                                                                                                               |
| -------------- | --------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- | ---------------------------------------------------------------------------------- | --------------------------------------------------------------------------------------------------------------------------------------------- |
| **Requester**  | Nothing                                                                                                                                                                                                                                             | Sends requests and follows their own                                               | The same for every type inside                                                                                                                |
| **Reader**     | Opens everything and comments. Changes nothing else                                                                                                                                                                                                 | Opens and comments on every request of the type, only when given on that very type | Reads every project and list inside. Opens no requests                                                                                        |
| **Editor**     | Creates and changes work items, docs and views                                                                                                                                                                                                      | Nothing                                                                            | The same in every project and list inside                                                                                                     |
| **Resolver**   | Nothing                                                                                                                                                                                                                                             | Sees the type's requests once they are open, takes and solves them                 | The same for every type inside                                                                                                                |
| **Maintainer** | Editor, plus statuses, labels, fields, settings and archiving                                                                                                                                                                                       | Nothing                                                                            | Also creates, moves and deletes folders, projects and lists, and looks after the department's status sets, labels, work item types and fields |
| **Manager**    | Maintainer, plus people and roles, deleting, automation, other people's time, and money                                                                                                                                                             | Builds the type: form, steps, people. Reads every request, assigns and shares      | Also creates request types and issue types; on the department itself also manages its members, teams and settings                             |
| **Owner**      | Exactly one named active person on the organization: everything `Admin` can do, plus `org.admins.manage` (grant/revoke `Admin`) and transferring ownership (outgoing Owner becomes `Admin`). Opens no private content by itself (FR-04.7, FR-04.23) |                                                                                    |                                                                                                                                               |
| **Admin**      | On the organization only: people, departments, teams, roles, sign-in, email, AI, look, audit log — cannot grant or revoke `Admin` or `Owner`. Opens no content by itself                                                                            |                                                                                    |                                                                                                                                               |

Approver is no row of this table (FR-04.19): an approver decides and comments on their own step and opens only the requests that reach it.

## Edge cases

- An approver keeps read access to requests they decided on.
- Opening a link without access gives the same answer as a link that does not exist.
- An org admin who becomes the fallback approver for a request can open that request only.
- A person who is both an Admin and the Manager of a department sees that department's requests because of the second role.
- A Manager of one folder is a manager of that folder only. The department's approval fallbacks, stand-ins and the "at least one manager" rule ask for a Manager of the department itself.
- To close one folder to the rest of a department, the department removes its default (FR-04.16) and gives Reader folder by folder. There is no other way, by decision.
- A Requester on the organization may send to every request type. Nothing else that is given on the organization reaches a request.
- A project that was put into a department before the change of FR-04.22 and would open to more people by it goes back among the shared projects, and its managers and the department's are told. Moving it in again shows who gains first (FR-36.9).
- Someone with direct access to the server or database can still read stored data. These rules cover the product, not the machine it runs on.
