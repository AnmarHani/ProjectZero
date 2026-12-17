# Organization Work Platform

One internal tool where an organization plans projects and where departments receive, approve and resolve requests.

## People and access

**Person**:
Someone with an account. One email address means one **Person**, whichever way they sign in.
_Avoid_: User account, member (on its own)

**Manager**:
The **Person** another **Person** reports to. Used to route approvals.
_Avoid_: Supervisor, boss, line manager

**Group**:
A named set of **People**, for example "Laptop approvers". It has no managers and owns nothing.
_Avoid_: Team

**Department**:
An organizational unit with members and one or more **Department managers**. It owns **Request types** and a **Queue**.
_Avoid_: Team, division

**Audience**:
Any mix of **People**, **Groups**, **Departments** or everyone, used wherever the product asks "who?".
_Avoid_: Principal, assignees

**Role**:
A named set of permissions.
_Avoid_: Permission level, access level

**Grant**:
One rule giving an **Audience** a **Role** in a place: the organization, a **Department** or a **Project**.
_Avoid_: Permission, assignment

**Org admin**:
A **Person** who runs the system: people, **Roles**, branding, email and sign-in. Being one does not allow reading **Requests** or **Tasks**.
_Avoid_: Superuser, owner

**Emergency access**:
An **Org admin** opening one private item for a limited time, with a written reason that its managers are told about.
_Avoid_: Break-glass, override

## Work

**Work item**:
Anything tracked to completion. Every **Work item** has exactly one **Work item type**.
_Avoid_: Ticket, card

**Work item type**:
The definition of a kind of **Work item**: its fields, statuses and **Category**.
_Avoid_: Template, issue type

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
A **Work item type** owned by a **Department**, adding a **Form**, an **Approval chain**, **Resolvers** and the **Audience** that may submit it.
_Avoid_: Service, request template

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
A **Person** who must decide in an **Approval step**.

**Stand-in**:
The **Person** who decides in an **Approver's** place while they are on leave.
_Avoid_: Delegate, backup

**Requester**:
The **Person** who submitted a **Request**.
_Avoid_: Customer, reporter

**Resolver**:
A **Person** allowed to take and complete **Requests** of a **Request type**.
_Avoid_: Doer, agent, technician

**Queue**:
A **Department's** open **Requests**.

**Time target**:
The working time allowed to respond to or resolve a **Request**.
_Avoid_: SLA, deadline

## Projects and reporting

**Project**:
A planned body of **Tasks** with members, dates and optionally **Clients**.

**Client**:
An outside company or person a **Project** is for. A **Client** is a record and cannot sign in.
_Avoid_: Customer, guest

**Dashboard**:
A page of **Cards**.

**Card**:
One chart, number, table or text block on a **Dashboard**.
_Avoid_: Widget
