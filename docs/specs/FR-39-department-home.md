---
name: fr-39-department-home
description: "A home page for each department"
project: ClickUp
type: spec
status: confirmed
priority: should
requires: [FR-03, FR-11, FR-36]
---

# FR-39: A home page for each department

**Status: confirmed by the owner on 2026-12-18.** The owner asked for "quick links or maybe docs, maybe a home for each department", and said to build this proposal for it. The reasons and the options that were not chosen are in the table at the end.

**Story:** As a member of a department, or someone who asks it for things, I want one page for the department, so that its useful links, its key documents, what I can ask it for and its work are in one place.

## Acceptance criteria

- **FR-39.1** WHEN a person selects a department's name in the sidebar, the system shall open the department's home page. The arrow beside the name shall still open and close its branch of the tree.
- **FR-39.2** The home page shall be open to everyone for whom the department is in the sidebar, and to nobody else (FR-36).
- **FR-39.3** The home page shall show, in this order: a short text "About" in the person's language, the department's quick links, its pinned documents, what the person can ask the department for, and the places of the department that the person can open.
- **FR-39.4** A quick link shall have a title in English or Arabic, or both, and an address that starts with `https://`. A department shall have at most 12 quick links, in an order its managers choose.
- **FR-39.5** A pinned document shall be a page (Plane's Pages) of a project or list in the department. A department shall have at most 12 pins. A person shall see a pin only if they may open that page; nothing shall say that a hidden pin exists.
- **FR-39.6** "What you can ask for" shall list the request types of the department that the person may submit, each opening the New request window on that type (FR-11). WHERE the person may submit none, the section shall not be shown.
- **FR-39.7** Who may change the department's settings shall be able to change "About", the quick links and the pins on the page itself. Each change shall be recorded in the audit log (FR-06).
- **FR-39.8** WHERE the department has no text, no links and no pins, a person who may change them shall see a short invitation to add them, and anyone else shall see only the sections that have content.

## Edge cases

- A pinned page that is archived, deleted, made private or moved out of the department disappears from the page for everyone; its pin is removed when a manager next saves the pins. A pin that is still valid but that the saving manager cannot open is kept.
- A page that is private to its owner can be pinned only by its owner, and only the owner sees that pin.
- A request type that is paused or retired is not listed.
- "About" is plain text with line breaks, at most 1,000 characters in each language. Links in it are not made clickable; quick links are for that.
- In Arabic the page mirrors, and a link or pin without an Arabic title shows its English one.
- A person who is in no department sees no department home, and the address of one answers as a page that does not exist.

## Decisions made for you

| # | Decision | Why | Options not chosen |
|---|---|---|---|
| D-1 | One home page per department, opened from its name in the sidebar | Today a department's name only opens its branch of the tree; it has nowhere to land. A page is the natural place for "a home for each department" | Links listed under the department in the sidebar: the sidebar is already the tree of places, and twelve more rows would push the places down |
| D-2 | "Docs" means pins to existing Pages, not a new kind of document | SRS section 3 keeps a built-in knowledge base out of scope, and A-09 sends help articles elsewhere. Plane's Pages already exist in every project, with their own access, editor and history | A knowledge base with its own pages, folders and search: large, and out of scope unless the owner decides otherwise. A "Handbook" project per department: works today without code, but gives no landing page |
| D-3 | Quick links work like the Shortcuts on Home (FR-01.7): a title in two languages and an `https` address | Same rule, same editor, nothing new to learn | Any address, such as `http` or a file share: a plain `http` link can be read and changed on the way, and the browser blocks most file links |
| D-4 | The page lists what the person may ask for and the places they may open | These already exist and are already scoped per person, so the page costs no new access rule | A list of the department's recent work: each person's list would differ, and "Your work" already has it |
| D-5 | Department managers edit it, through the existing right to change the department's settings | No new role or permission | A separate "editor of the home page" right: possible later if the owner wants it |
