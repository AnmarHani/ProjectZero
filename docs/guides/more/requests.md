# Ask a department for something

A request type is a form that people fill in to ask a department for something, such as a new laptop. Open the three dots of a department in the sidebar and choose **Request types** to build one. Your draft is saved while you work, and nobody sees a change before you publish it.

## Choose how a question is answered

| Type                               | The answer                                                                         |
| ---------------------------------- | ---------------------------------------------------------------------------------- |
| Short text, Long text              | What the person writes                                                             |
| Number, Amount of money, Rating    | A number. You choose the currency of an amount, and a rating is one to five stars. |
| Date, Date and time                | A day, or a moment that everyone reads in their own time zone                      |
| Yes or no                          | A box to tick. If you require it, it has to be ticked.                             |
| One choice, Several choices        | From the options you write                                                         |
| Person, Several people, Department | People and departments that the requester knows                                    |
| Email, Phone, Link                 | Checked while the person writes, and easy to open from the request                 |
| File, Several files                | From the person's computer or phone                                                |

[Custom fields](../en/work.md#custom-fields) of work items have the same types. There an answer can also be a column, a filter and part of an export.

## Ask and approve only when it matters

A question, a section and an approval step can stand under a condition. Select it and press **Only when**. For example, ask for a quote only when the estimated price is above 1,500 USD, and let finance approve only then. The approval as a whole can have a condition too.

- A question or a section can depend on the questions above it, a step on every question. Both can also depend on the department of the requester.
- A hidden question needs no answer, and an answer that was written there is not kept. A question that depends on a hidden one finds no answer.
- A step that is not needed is skipped, and nobody is asked. The request says why, such as “Skipped: Estimated price is not above 1,500 USD”. If the reason is the department of the requester, only the requester reads it.
- **Preview** hides and shows questions while you try answers.
- When you publish, the app checks every condition. It names the question and its place if a condition depends on a question that is gone, stands below, or no longer has that answer.

## Files

A request takes 20 files of up to 25 MB each, or less if your server allows less. Programs and web pages are refused, also when they have another ending, because opening one could run it.

Files open only through the request, and the app asks each time whether the person may still read it. A file in a private note is only for those who can read the note. A file in a draft is only for its writer and is deleted with the draft.

## Talk about it

**Activity and comments** shows what happened and what people wrote in one list. Type `@` to mention someone. Only people who can read the request are offered, and in a private note only those who can read the note.

You can edit or delete your own comment for 15 minutes. After an edit it says so.

## See who can read it

**Who can read this request** is in the window before you send, and beside the request afterwards. Choose **Show each person and why** to see everyone once, with each reason: they asked for it, they approve a step, they resolve such requests, they manage the department, or they were given emergency access until a certain time. The last line says whether org admins can read it.

**Let org admins read it** opens one request to them, with a reason that stays in the history of the request and in the audit log. The requester and those who manage such requests have the button, and **Stop sharing with org admins** ends it.

## While an approver is away

Under **Leave and stand-in** in your preferences you say when you are away and who decides for you. Your stand-in sees only the requests that wait for your decision, only while you are away, and loses them when you are back. A decision that they made stays theirs, and the request says for whom they made it.

- Without a stand-in, or if the stand-in is away or asked for the request, your manager decides. If that is not possible either, a manager of the department does.
- Nobody decides about a request that they asked for or sent, also not for somebody else.
- If nobody at all can decide at a step, the request waits and is tried again every 15 minutes. It goes on once somebody can. After a day the managers of the department are told.
- Everyone sees that you are away and until when. The dates of a later leave and your stand-in are known only to you, to your stand-in and to those who manage people.

## Ask for somebody else

Managers and resolvers can send the requests of their department for others. **For** at the top of the form names the person, who is told once the request is sent. Both can read it and neither can approve it.

## Ask again

A closed request stays closed. **Ask again** starts a new draft with the same answers, and the two requests link to each other. Files and answers that no longer fit the form are left out.

## Copy a request type

**Copy** in the menu of a request type makes a draft with the same form, approval steps and settings, in any department or folder where you may build request types. People and roles are not copied.

## Give statuses your own names

In the settings of a department, under **Statuses**, you can add names of your own for the steps from Open onward, such as “Waiting for the supplier”. Each counts as one of the standard statuses in lists, reports and time targets, and that cannot be changed later. If you delete one that is in use, its requests move to another status that means the same.

## Time targets

The people who work on a request are told when a fifth of its time is left, and the managers if nobody has taken it. When the target has passed, both are told. Each of these comes once, also if the clock is paused in between. The page of the request shows the time that is left, as its row does.

## How many requests wait

**Analytics**, then **Overview** shows for each department whose requests you read how many wait, are open, in progress, resolved and late, and which one has waited longest. Org admins see the counts of every request type, and nothing that leads to a request.

## Emergency access and deleting for good

An org admin can read one request for 24 hours with **Emergency access**, by its number and with a reason. The managers of the department are told, and the audit log keeps every reading. Private notes stay hidden.

A request that must not exist any more is deleted by two people. An org admin asks for it with a reason, and a manager of the department agrees or keeps the request. It goes with its answers, comments, files and decisions. The audit log keeps the number, both names and the reason.

The closed requests of a department that ended before a day go the same way, all at once. A manager of the department asks in its settings, and another manager or an org admin agrees. Open requests and drafts stay. The audit log keeps the count, the day and both names.
