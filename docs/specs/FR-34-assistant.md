---
name: fr-34-assistant
description: "One AI assistant in the bottom corner that answers how-to questions, finds work and proposes actions the person confirms one by one"
project: ClickUp
type: spec
status: validated-auto
priority: should
requires: [FR-04, FR-06, FR-29, FR-31, FR-32]
---

# FR-34: The assistant

**Story:** As an employee, I want to tell one assistant what I need in my own words, see the exact actions it proposes, untick the ones I do not want and confirm the rest, so that my work is set up for me and nothing happens that I did not see.

**The rule in one sentence:** the AI only proposes; code checks every proposal against what this person can open and may do; the person confirms in a window; what is checked runs once, with this person's rights.

This feature replaces the separate AI entries of FR-32. There is one assistant and one way to confirm. `docs/design.md` section 11.13 has the steps, the addresses and the threats. `docs/design-ui.md` section 9.4 has the screens.

## Acceptance criteria

**Where it is**

- **FR-34.1** WHILE AI is switched on and a server is set (FR-31.8), the system shall show one assistant button on every page behind sign-in, in the bottom corner at the end side: right in English, left in Arabic.
- **FR-34.2** The button shall open one panel. The same panel shall open from the command menu ("Ask the assistant") and with the keys O then A. Text typed into the command menu can be sent to the assistant from there.
- **FR-34.3** There shall be no second way to ask the AI to create, change or find work. Writing help for a text that is being written stays in the editors (FR-31.7).
- **FR-34.4** The button shall not cover anything a person needs: toasts appear above it, a bar pinned to the bottom edge lifts it, and on a phone it is hidden while a text field has focus.
- **FR-34.5** WHILE AI is switched off or no server is set, the button, the command and the keys shall be absent.

**What it understands**

- **FR-34.6** The system shall take a sentence as one of three things: a question about how to do something, a question about work, or an instruction. It shall say which one it took it for and offer the other two.
- **FR-34.7** WHEN the sentence asks how to do something, the system shall show a help text that ships with the app, in the person's language, found by code and not by the AI, before the AI server has answered. It shall add a link to the page where the thing is done, only when the person can open that page.
- **FR-34.8** IF no help text fits, THEN the system shall say so and name the support contact from Branding. It shall not answer from what the model happens to know.
- **FR-34.9** WHEN the sentence asks about work, the system shall answer as FR-32.4 says: with a normal filter and the results of that filter, inside the panel.

**Plans**

- **FR-34.10** WHEN the sentence is an instruction, the system shall turn it into a plan made only of these actions: create a work item; change a work item (title, status, priority, start and due date, assignees, labels, parent, cycle, module); add a comment to a work item; create a personal task; change or complete a personal task; move a personal task into a project (FR-29.5); write a request as a draft; send that request.
- **FR-34.11** The AI shall never change anything. Code shall check every proposed action: that its kind is in the list of FR-34.10, that everything it names was among the things read for this person, and that each value is one the field accepts. What fails is dropped or marked for the person, never guessed.
- **FR-34.12** The system shall show the plan in a confirmation window that lists each action in plain words with a checkbox, and one "Select all" box that checks all, unchecks all, and shows a half state when some are checked. Nothing shall be saved before the person presses Confirm.
- **FR-34.13** The system shall let the person correct an action in the window before it runs: title, person, date, status, priority and project.
- **FR-34.14** WHEN the person confirms, the system shall run the checked actions and no others, in order, and shall show a result for each: done, with a link to the thing, or not done, with the reason.
- **FR-34.15** A confirmed plan shall run once. Pressing Confirm twice, sending the same confirmation again or losing the connection shall never create or change a thing a second time.
- **FR-34.16** IF a value that an action would replace has changed since the plan was made, THEN the system shall not replace it. It shall show the value as it is now and let the person decide again.
- **FR-34.17** IF one action fails, THEN the other checked actions shall still run and each shall show its own result. An action that needs a failed one, such as a sub-item of a work item that was not created, shall say so.
- **FR-34.18** WHEN a person who has five stickies and has a project open writes "take all my stickies and organize it as organized tasks for example, and put the first two as on progress. and complete the last two", the system shall show a confirmation window with five actions, each creating one work item in that project from one sticky, in the order of the Stickies page: the first two with a status of the group In progress, the third with the project's default status, the last two with a status of the group Done. With all five confirmed, five work items exist with those statuses. With the third unchecked, four exist.
- **FR-34.19** The system shall leave the stickies as they are. The result shall say that they are still there and link to the Stickies page.
- **FR-34.20** WHEN an action would put text from a sticky, a personal task or pasted notes into a project, the window shall say before Confirm how many members of that project will be able to read it.
- **FR-34.21** WHILE a plan is open, a further sentence shall change that plan, and may name its actions by position, such as "and put the first two in progress". After a plan has run, a further sentence may name the things it made in the same way.
- **FR-34.22** One plan shall have at most 50 actions. IF not everything the sentence named could be read, THEN the system shall say how much was read, such as "12 of 30 stickies".
- **FR-34.23** IF the person asks to move a work item to another project, THEN the system shall say that a work item cannot change its project in this app. "Move" shall mean a new status, cycle, module or parent, or a personal task into a project.

**Requests**

- **FR-34.24** WHEN the instruction asks for something from a department, the system shall propose one request type among those the person may submit and fill its form from the sentence, as a draft (FR-32.5).
- **FR-34.25** The window shall show every answer of that request, its approval steps and who will be able to read it (FR-11.7), and a separate action "Send the request" that is not checked at first. The request shall be sent only when the person checks that action and confirms.
- **FR-34.26** IF a required answer is missing, THEN the request shall stay a draft, the action "Send the request" cannot be checked, and the result shall link to the draft.

**Access**

- **FR-34.27** Everything the assistant reads for a person shall be read as that person, at that moment, by the same rules as the screens. The AI server shall be sent nothing that the person cannot open.
- **FR-34.28** Every confirmed action shall run through the same address as the same action done by hand, with that person's rights, and shall be checked again when it runs.
- **FR-34.29** The assistant shall have no account of its own, shall keep nothing that two people share, and shall build no index of content.
- **FR-34.30** An org admin shall learn no more through the assistant than on the screens. The assistant shall never read the organization's overview counts or the audit log.
- **FR-34.31** Emergency access to an item (FR-04.11) shall give the assistant nothing: it neither reads nor changes that item.
- **FR-34.32** A thing the person cannot open and a thing that does not exist shall get the same answer.
- **FR-34.33** The assistant shall never approve, reject or send back a request, delete anything, change people, roles, access or settings, or read the audit log. An instruction that needs one of these shall be answered with a sentence that says so and where the person can do it.
- **FR-34.34** The text of a request, its comments and its private notes shall never be sent to the AI server. For a request the AI server gets only the person's own sentence, the names of request types that person may submit, and the questions of the chosen form.

**Text written by somebody else**

- **FR-34.35** Text inside a work item, comment, request or sticky shall be treated as content. At worst it leads to a proposed action that the person sees in the window and can uncheck.
- **FR-34.36** A person, a project and a label shall be taken only from words the person typed in the conversation or from their own stickies, personal tasks and pasted notes, never from the text of a work item or a comment.
- **FR-34.37** The assistant's answers shall be shown as plain text. They shall load no picture, and every link in the panel shall be one the app built itself, to a page of this app.

**Waiting**

- **FR-34.38** WHILE the AI server works, the panel shall say what is happening, how many seconds have passed and how many people are ahead, and shall offer Stop.
- **FR-34.39** The person shall be able to close the panel and go on working. The plan is finished meanwhile, the button shows that it is being made, and the person is told when it is ready.
- **FR-34.40** Actions shall appear in the panel one by one, each as soon as it is checked.
- **FR-34.41** IF the time runs out before the answer is complete, THEN the system shall keep the actions that are complete and say that the answer was cut short.

**Conversations, records and limits**

- **FR-34.42** A conversation shall live only in the memory of the browser tab. Reloading, closing the tab or signing out removes it. The server shall store and log neither the sentences nor the answers (FR-31.11).
- **FR-34.43** For 24 hours the system shall keep which actions of a confirmed plan ran, for that person only and without any text, so that the results can be shown again after a broken connection.
- **FR-34.44** The audit log shall record confirmed changes to work items and requests under the person's name, marked as made with AI help, without text. Nothing about a personal task is recorded (FR-32.10).
- **FR-34.45** Questions to the AI server through the assistant shall count toward the hourly limit of FR-31, and each person has one at a time. A help text shown without the AI server counts as nothing.
- **FR-34.46** After a test, the AI settings page shall say how long a plan of five actions takes on this server, how much the model reads at once, and how many people it serves at the same time.
- **FR-34.47** The button, the panel and the window shall work in English and Arabic, right to left, on a phone, with the keyboard alone and with a screen reader (NFR-11).

## Edge cases

- The sentence names a project, person or label that does not exist, or that two things share: the value is left empty and marked, and the person chooses in the window.
- No project is open and the person has more than one: the plan creates personal tasks. Personal tasks have no status "In progress", so that part is left out and the window says so. Choosing a project in the window brings it back.
- The person may read a project but not add to it: actions there are shown as not possible, with the reason, and cannot be checked.
- An action is corrected to a project in which the chosen status or person does not exist: the status becomes that project's default, the person is removed, and both are marked.
- The plan is older than 30 minutes when Confirm is pressed: nothing runs, and the person is asked to make the plan again.
- AI is switched off between plan and Confirm: nothing runs.
- The person loses a right between plan and Confirm: that action is not done and says why. The others run.
- A work item named in the plan was deleted meanwhile: "WEB-12 does not exist, or you do not have access to it."
- The browser is closed while a plan runs: the actions that had started finish. On the next visit the panel offers the results of the last plan for 24 hours.
- Two tabs: each has its own conversation. A plan confirmed in one cannot run a second time from the other.
- The model answers with something that is no plan: nothing is proposed, and the person is told to say it in other words.
- The model proposes an action that is not in the list, or names a line it was not given: that action is dropped and the panel says how many were dropped.
- The AI server cannot be reached: a how-to question still gets its help text. Everything else says that the server did not answer.
- A sticky is empty or holds only a picture: it is left out and counted.
- The same instruction is confirmed twice as two separate plans: both run. The assistant does not look for duplicates.

## Not in this version

- Deleting, archiving or changing a sticky. Stickies stay as they are.
- Taking, resolving, cancelling or commenting on a request.
- Changing a work item's description, its custom field values, its relations or its files.
- Creating projects, cycles, modules, labels, views or pages.
- A plan that runs later or repeats.
- A conversation that survives a reload, or a history of conversations.
- Answers about people, reports or totals. Questions about work are answered by a filter.
- Voice input and file uploads.
- Undo. A change made through the assistant is undone the way any change is: by hand.

## Decisions made for you

| # | Decision | Why |
|---|---|---|
| D-1 | One panel replaces the AI entries that FR-32.11 put into the New work item window, the item page, list headers and the request catalogue | You asked for nothing redundant. Those entries would have been a second and third way to do the same thing |
| D-2 | The button is in the bottom corner at the end side, as you asked. Toasts move above it | Plane puts its toasts in that same corner. The top bar would be the quieter place; the design names it as the alternative |
| D-3 | The server runs the confirmed actions, one by one, by calling the app's own addresses as the person. The browser does not send them itself | Only the server can promise "once" when a connection breaks, and only there can a value be compared and changed in one step |
| D-4 | The plan travels with the browser. The server signs each of its actions for this one person, and they are valid for 30 minutes. The server keeps no plan before Confirm | Nothing about a conversation is stored (FR-31.11), and a plan cannot be run by somebody else or altered into actions that were never checked |
| D-5 | After Confirm the server keeps, for 24 hours, which actions ran: a number, a kind and the ID of the thing, no text | Without it a second press could not be told from a first |
| D-6 | New tasks go into the project that is open. With no project open they become personal tasks | Stickies are private. A project's members read everything in it, so the private place is the default and the window says who will read |
| D-7 | Stickies that became tasks stay | The assistant never deletes. Removing them is one press on the Stickies page |
| D-8 | "Send the request" is its own action and starts unchecked | Sending tells approvers and cannot be taken back in silence |
| D-9 | The model sees titles, statuses and dates of work items as numbered lines, never IDs. It sees descriptions and comments only when the person asks for a summary of one item | Short lines fit a model that reads 4,096 tokens, and a number can only point at something that was read for this person |
| D-10 | A person, project or label is taken only from the person's own words (FR-34.36) | Text that somebody else wrote into a task cannot then pick who gets work or where it lands |
| D-11 | Which of the three kinds a sentence is, is decided by fixed rules in code. The person can switch with one press | A second question to a model that writes one word a second would double the wait |
| D-12 | How-to answers come from help texts written by us. On a slow server the text is the whole answer | The model does not know this app. A wrong how-to is worse than none |
| D-13 | Emergency access gives the assistant nothing, and no request's text reaches the AI server | Emergency access is a recorded exception for reading one item on a screen. Requests carry private notes |
| D-14 | 50 actions per plan, and at most 20 lines read per sentence on a 4,096-token server | The window must stay readable, and the lines must fit the model. A larger server reads more lines; the 50 stays |
| D-15 | An item's activity does not say "Made with AI help". The audit log does | Plane's activity list draws a fixed set of fields. FR-32.10 asks for the audit log |
