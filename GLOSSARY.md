# Organization Work Platform

One internal tool where an organization plans projects and where departments receive, approve and resolve requests.

## People and access

**Person**:
Someone with an account. One email address means one **Person**, whichever way they sign in.
_Avoid_: User account, member (on its own)

**Manager**:
The **Person** another **Person** reports to. Used to route approvals.
_Avoid_: Supervisor, boss, line manager

**Team**:
A named set of **People**, for example "Service desk". It belongs to the organization or to one **Department**, and has one or more **Leads**. It owns nothing; it is given **Roles** and work.
_Avoid_: Group, squad, sub-department

**Lead**:
A member of a **Team** who decides who is in it.
_Avoid_: Team manager, owner

**Department**:
An organizational unit with members and one or more **Managers**. It holds **Folders**, **Projects**, **Lists**, **Request types** and **Issue types**, and has one page "Requests".
_Avoid_: Team, division

**Place**:
Something a **Role** can be given on: the organization, a **Department**, a **Folder**, a **Project**, a **List**, a **Request type** or an **Issue type**. Places form one tree.
_Avoid_: Workspace, space, scope, resource

**Folder**:
A named part of a **Department** that holds **Projects**, **Lists**, **Request types** and **Issue types**. Folders have one level.
_Avoid_: Sub-department, space, category

**Audience**:
Any mix of **People**, **Teams**, **Departments** or everyone, used wherever the product asks "who?".
_Avoid_: Principal, assignees

**Role**:
A named set of permissions, the same on every kind of **Place**. Built in: Requester, Reader, Editor, Resolver, Maintainer, Manager, Admin.
_Avoid_: Permission level, access level, permission group

**Reader**:
A **Role**: opens and comments, changes nothing else.
_Avoid_: Viewer, guest

**Editor**:
A **Role**: creates and changes **Work items**, docs and views.
_Avoid_: Member (as a role)

**Maintainer**:
A **Role**: an **Editor** who also looks after structure: **Folders**, **Projects**, **Lists**, statuses, labels and fields.

**Manager** (role):
A **Role**: a **Maintainer** who also decides about people and **Roles**, and builds and reads **Request types**. "The manager of a department" is a **Person** with this role on the **Department** itself. Not the same as the **Manager** a **Person** reports to; where both could be meant, write "the person's manager".
_Avoid_: Department manager and Project manager as names of roles, owner

**Grant**:
One rule giving an **Audience** a **Role** on a **Place**. It holds for everything inside that **Place**, also for what is added later.
_Avoid_: Permission, assignment

**Org admin**:
A **Person** with the **Role** Admin on the organization, who runs the system: people, **Departments**, **Teams**, **Roles**, branding, email and sign-in. Being one does not allow reading **Requests** or **Tasks**.
_Avoid_: Superuser, owner

**Emergency access**:
An **Org admin** opening one private item for a limited time, with a written reason that its managers are told about.
_Avoid_: Break-glass, override

## Work

**Work item**:
Anything tracked to completion. Every **Work item** has exactly one **Work item type**.
_Avoid_: Ticket, card

**Work item type**:
The definition of a kind of **Work item**: its fields and **Category**.
_Avoid_: Template

**Category**:
Task, Issue or Request. It describes what a **Work item type** is for and does not change how it works.

**Task**:
A **Work item** that belongs to a **Project**.

**Personal task**:
A private entry that belongs to one **Person** and that nobody else can see. It becomes a **Work item** when it is moved into a **Project**.
_Avoid_: To-do, private task

**Request**:
A **Work item** submitted by a **Requester** to a **Department**. Covers the Issue category ("my email is broken") and the Request category ("I need a laptop").
_Avoid_: Ticket, case

**Request type**:
A **Work item type** of a **Department**, by which people ask for something. It adds a **Form** and an **Approval chain**. Who may send, resolve and read is decided by **Roles** on it.
_Avoid_: Service, request template

**Issue type**:
A **Request type** of the category Issue, by which people report a problem.
_Avoid_: "issue" for a **Work item**, incident type

**Form**:
The questions a **Requester** answers when submitting a **Request**.

**Custom field**:
A typed value added to **Work items** beyond the built-in ones.
_Avoid_: Property, attribute

**Formula**:
A **Custom field** whose value is calculated from other fields.

## Approval and resolution

**Approval chain**:
The ordered **Approval steps** of a **Request type**. It may be empty.
_Avoid_: Workflow, approval flow

**Approval step**:
One stage of an **Approval chain**, with one or more **Approvers** and a rule: all must approve, or any one decides.
_Avoid_: Chain (for a single stage), level

**Approver**:
A **Person** who must decide in an **Approval step**. Nobody is given this by hand: it follows from the step.

**Alternative**:
People or **Teams** named in an **Approval step** who decide when the step is handed over or has no **Approver** left.
_Avoid_: Backup, deputy, stand-in (a **Stand-in** replaces one person on leave)

**Hand over**:
To ask the **Alternative** of a late **Approval step** as well. A switch of its own; without it a late step only shows that it is late.
_Avoid_: Escalate, delegate, auto-approve

**Stand-in**:
The **Person** who decides in an **Approver's** place while they are on leave.
_Avoid_: Delegate, backup

**Requester**:
The **Person** who submitted a **Request**.
_Avoid_: Customer, reporter

**Resolver**:
A **Person** with the **Role** of that name for a **Request type**: they see its **Requests** once open, take them and solve them.
_Avoid_: Doer, agent, technician

**Queue**:
A **Department's** open **Requests**, shown on its page "Requests".

**Time target**:
The working time allowed to respond to or resolve a **Request**, or to decide an **Approval step**.
_Avoid_: SLA, deadline

## Projects and reporting

**Project**:
A planned body of **Tasks** with dates and optionally **Clients**. It sits in a **Folder**, in a **Department**, or directly in the organization (a shared project).

**List**:
A **Place** like a **Project**, for routine, repeating and shared **Tasks**, without cycles and modules. Not the list layout of a page.
_Avoid_: Area, board

**Status group**:
One of six fixed kinds of status: Backlog, Todo, In progress, Blocked, Done, Cancelled.
_Avoid_: State group, category

**Status set**:
A named collection of statuses, at least one per **Status group** Todo and Done. A **Project** or **List** uses one whole set.
_Avoid_: Workflow, scheme

**Doc**:
A written page inside a **Project** or **List**.
_Avoid_: Page (for a doc), wiki

**Client**:
An outside company or person a **Project** is for. A **Client** is a record and cannot sign in.
_Avoid_: Customer, guest

**Dashboard**:
A page of **Widgets**.

**Widget**:
One chart, number, table, list or text block on a **Dashboard**. Older text and the code say "card".
_Avoid_: Tile, panel

## Templates

**Template**:
A saved plan of a **Work item** with its sub-items, of a cycle or of a **Project**, that is used again and again. It gives no access to anything.
_Avoid_: Blueprint, preset, recipe

**Variable**:
A blank in a **Template** that is filled in each time the **Template** is used, for example "Employee" or "Launch date".
_Avoid_: Placeholder, parameter, token

**Date rule**:
How one date of a **Template** is worked out, for example "3 working days before Launch date".
_Avoid_: Offset, relative date

**Run**:
One press of "Create" on a **Template**: one thing or many things made from it, by one **Person**.
_Avoid_: Instance, batch, job

**Schedule**:
A rule that uses a **Template** by itself, daily, weekly, monthly, yearly or a number of days after the last one is finished.
_Avoid_: Recurrence, cron
