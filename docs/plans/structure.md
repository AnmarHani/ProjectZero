# OrgDesk: the new structure

For the owner to confirm. The pictures are in [mockups/structure.html](../mockups/structure.html): nine screens, English and Arabic, light and dark, and what looks pressable can be pressed. Nothing is built yet.

## 1. One tree of places

```
Northwind (organization)
├─ IT (department)
│  ├─ Requests            the page with everything sent to IT
│  ├─ Support (folder)
│  │  ├─ New laptop       request type
│  │  ├─ Report a fault   issue type
│  │  └─ Daily checks     list
│  ├─ Infrastructure (folder)
│  │  └─ Network upgrade  project
│  └─ Intranet            project, not in a folder
├─ HR (department) …
└─ Office move 2027       shared project, in no department
```

- A department holds folders, projects, lists, request types and issue types. A folder holds the same, except folders. There are no sub-departments.
- A **list** is for routine, repeating and shared tasks. It has the same tasks, roles and views as a project, without cycles and modules, and can become a project later.
- An **issue type** is a form for reporting a problem. A **request type** is a form for asking for something. Both arrive on the department's Requests page.
- "+" on the organization adds a department or a shared project. "+" on a department or folder adds what the person's role allows. Every place has a three-dots menu: People and roles, Move, Settings.
- The word "Workspace" is gone. A person sees only the places where they have a role.

## 2. One rule for access

**Somebody has a role on a place.** Somebody is a person, a team, a department's members, or everyone. The role then holds for everything inside that place, also for what is added later. Roles only add up. Nothing takes access away, and there is no "Private" switch: what must stay closed is put in a place of its own.

One window, "People and roles", shows this for every place: who, which role, and where it comes from ("Given here" or "From IT"). A role that comes from above is changed above.

| Role | In a project or list | On a request type or issue type | Given on a department or folder |
|---|---|---|---|
| **Requester** | Nothing | Sends requests and follows their own | The same for every type inside |
| **Reader** | Opens everything and comments. Changes nothing else | Opens and comments on every request of the type, but only when given on that very type | Reads every project and list inside. Opens no requests |
| **Editor** | Creates and changes work items, docs and views | Nothing | The same in every project and list inside |
| **Resolver** | Nothing | Sees the type's requests once they are open, takes and solves them | The same for every type inside |
| **Approver** | Nothing | Decides and comments on their own step. Opens only requests that reach that step | Not given by hand: it comes from the approval steps |
| **Maintainer** | Editor, plus statuses, labels, fields and settings | Nothing | Also creates and moves folders, projects and lists |
| **Manager** | Maintainer, plus people and roles | Builds the type: form, steps, people. Reads every request | Also creates request and issue types, manages members and teams, reads every request inside |
| **Admin** | On the organization only: people, departments, teams, sign-in, email, look, audit log. Opens no content by itself | | |

Two rules sit on top of the table.

- **Requests stay private.** Reading a department or a folder never opens its requests. A request is opened by the person who sent it, the approvers of its steps, stand-ins, resolvers, managers, and readers given on that very type.
- **Department members are Readers** of their department's projects and lists. A department can change or remove this.

Custom roles stay possible. Every change of a role, a member or a place is recorded with who, when and what.

## 3. Teams

Teams replace groups and sub-departments. A team belongs to the organization or to one department. Admins create organization teams; a department's managers create its teams. Each team has a lead who adds and removes members. A person can be in many teams.

A lead can make an invite link. It works only for company email addresses, ends after 7 days, and nobody gets in before the lead approves them. Teams are never listed on the sign-in page. People who are signed in can ask to join a team.

## 4. Five examples

1. **A team that manages one folder and only reads another.** The team Networks is Manager on the folder Infrastructure and Reader on the folder Support. Mona Aziz, its lead, adds a project in Infrastructure and it is the team's at once. In Support she can read Daily checks and nothing more. The requests sent to Support stay closed to her.
2. **Salaries in HR.** HR removes the default "members are Readers" from the department. It gives its members Reader on the folder Recruiting only. The team Payroll staff gets Editor and Resolver on the folder Payroll. Nobody else in HR can open Payroll, and nothing needed a "Private" switch.
3. **Somebody who may only request.** "Everyone at Northwind" is Requester on Support. Dana Qasim from Sales sees New request and her own requests. She sees no IT folder, project or list, and no request of anyone else.
4. **A step whose approver is silent.** Step 2 of New laptop belongs to Huda Al-Sayed, with Karim Farouk as alternative and a time target of 2 working days. After one day she is reminded. After two the request says "Step late by 4h". If "Hand over when late" is on, Karim Farouk is asked too and the first decision counts. If it is off, the step stays with her and stays late. Nothing is ever approved by itself.
5. **An item given to a team.** Sara Haddad gives request IT-142 to the team Service desk. Its six members find it under Your work, My teams. Omar Khalil presses Take it and becomes the assignee. The team stays on the request, so Yusuf Nasser sees who has it and presses Join. Each of these steps is in the activity list.

## 5. Statuses, labels and fields

Six status groups are fixed and cannot be renamed: Backlog, Todo, In progress, **Blocked** (new, counts as not finished), Done, Cancelled. Each group starts with one status of its own name. People add their own inside a group, for example "Pending" under In progress. Todo and Done always keep at least one. The organization has a standard set, a department can have its own, and a project or list uses one whole set.

Labels, task types, custom fields and templates add up from the organization to the department to the project. A lower level adds to what comes from above and cannot change it.

## 6. Pages that change

- **Your work** is the start page and takes over Home: what is assigned to you, what waits for you, your teams' work, personal tasks, New request, quick links and recent items. Drafts becomes a tab. Stickies and Inbox stay.
- **Requests**, one page per department, lists everything sent to its types for those who may see it. Your work, To resolve shows the same rows across departments.
- **Dashboards** replaces Analytics: Mine, Shared with me, Ready-made. A dashboard is built by dragging, resizing and snapping widgets (number, charts, table, task list, calendar, timeline, workload, goal, text) and shared to view or to edit. A project can show its dashboards.
- **Moving** a project, list or folder: it takes the roles of the new place. A preview first says who gains access, who loses it and who keeps it. It needs Maintainer or Manager in both places.
- "Pages" is called **Docs** («المستندات»). Docs stay inside projects.

## 7. What gets simpler

| Today | New |
|---|---|
| Groups, departments and sub-department wishes | Departments and teams |
| Six roles in three families (organization, department, project) that do not cross | One set of roles, usable on any place |
| Four lists on every request type (requesters, approvers, resolvers, viewers) | Roles on the type, in the same window as everywhere |
| A resolver needs the role in the department and a place on each type's list | Resolver once, on a department, a folder or one type |
| Access given project by project | Given once on a department or folder; new projects inside have it |
| "Departments" and "Projects" as two sidebar sections | One tree |
| Home, Your work and Drafts as three entries | Your work |
| Analytics with separate tabs for dashboards and workload | Dashboards |
| Statuses differ from project to project | Shared sets with the same six groups everywhere |
