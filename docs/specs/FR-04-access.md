---
name: fr-04-access
description: "Roles and access"
project: ClickUp
type: spec
status: validated
priority: must
requires: [FR-02, FR-03]
---

# FR-04: Roles and access

**Story:** As an org admin, I want one clear rule for access, so that I can always tell who can do what and why.

## Acceptance criteria

- **FR-04.1** Access shall come from grants: an audience, a role, and a place (organization, department or project).
- **FR-04.2** The system shall provide the roles Org admin, Department manager, Resolver, Project manager, Member and Viewer.
- **FR-04.3** The system shall let org admins create custom roles from a list of permissions.
- **FR-04.4** A person's access shall be the sum of their grants; there shall be no deny rules.
- **FR-04.5** The system shall show, for any person and place, which grants give them access.
- **FR-04.6** The content of a request shall be visible only to its requester, the person who submitted it, its approvers, stand-ins, resolvers, listed viewers and its department's managers.
- **FR-04.7** The Org admin role shall allow running the system (people, roles, departments, branding, sign-in, email) and shall not by itself allow reading requests or project tasks.
- **FR-04.8** The system shall give org admins an overview with the number of requests by department, request type, status and age, and the name, manager and task counts of every project. The overview shall never show titles, answers, comments, files or the people involved in a request.
- **FR-04.9** Each request type shall have a switch "Org admins can read these requests", off by default, controlled by the department's managers. Turning it on shall affect new requests only.
- **FR-04.10** The system shall let a requester or department manager share a single request with org admins.
- **FR-04.11** IF an org admin must open content they have no access to, THEN the system shall require a written reason, limit the access to that item for 24 hours, record it in the audit log, and notify the department's or project's managers.
- **FR-04.12** WHEN an org admin gives themselves access, directly or through a group, department or role, the system shall notify the managers of the department or project affected.
- **FR-04.13** IF a person may not see an item, THEN the system shall not reveal it in lists, search, counts, notifications, exports, files or links. The exceptions are the org admin overview (FR-04.8), audit entries (FR-06.3), "Other work" hours (FR-26.5) and "Private task" dependencies (FR-22). Each shows only what its own requirement names.
- **FR-04.14** A person shall not be able to give anyone, by a grant or by membership, permissions they do not hold in that place. Org admins are the exception, and FR-04.12 then applies.

## Edge cases

- An approver keeps read access to requests they decided on.
- A project role gives no access to department requests, and a department role gives no access to projects.
- Opening a link without access gives the same answer as a link that does not exist.
- An org admin who becomes the fallback approver for a request can open that request only.
- A person who is both an org admin and a department manager sees their own department's requests because of the second role.
- Someone with direct access to the server or database can still read stored data. These rules cover the product, not the machine it runs on.
