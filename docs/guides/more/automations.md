# Automations in detail

The steps to a first automation are in the [guide](../en/automations.md). This page is for the canvas, values, branches and connections to other services.

## The canvas

The canvas runs from left to right. Each card says in one sentence what its step does. A dotted word is a setting that is still missing.

- **Add steps** with the **+** on a card or a line, or drag them from the list at the side.
- **Connect steps** by dragging from the dot at the end of one card to another card. A step can lead to several others, and several can lead to one.
- **Right-click a step** to rename, test, cut, copy, duplicate, switch off or delete it, or to add a step after it. A line and the empty canvas have menus of their own.
- **Select several** with Shift and a drag. The menu and the usual keys then work on all of them. Copied steps can also go into another automation.
- **Tidy up**, **Show everything** and **Undo** are in the bar at the bottom.

If you would rather read than draw, choose **View as list**. It shows the same steps from top to bottom and can do the same things. Phones always start with the list.

With the keyboard, the arrow keys go from step to step, Enter opens a step, plus adds one after it and Delete removes it. **More settings** in a step has **Goes on to**, which connects steps without a mouse.

## Use values from earlier steps

A step can use what the steps before it found or made. Type `{` in a text, or select the button in the field, and choose a value such as **Task › Title**. It appears as a chip in your text. The list shows examples, and the real values once you have tested.

Select a chip to see how it is written and to change it. A few changes that are often useful:

| You write                                        | You get                                  |
| ------------------------------------------------ | ---------------------------------------- |
| `{{ trigger.task.title \| upper }}`              | The title in capital letters             |
| `{{ trigger.task.due_date \| date: "d MMM" }}`   | The due date as 3 Mar                    |
| `{{ today \| add_workdays: 3 }}`                 | The third working day from today         |
| `{{ trigger.task.priority \| default: "none" }}` | The priority, or “none” if there is none |
| `{{ steps.n2.tasks \| count }}`                  | How many tasks a step found              |

## Branches, loops and waiting

- **If** goes one way when the conditions are met and another way when they are not. **Only continue if** ends there when they are not.
- **Choose a branch** compares one value with several cases.
- **For each** repeats the steps behind **Each entry** for every entry of a list, such as the tasks that **Find tasks** gives. Then it goes on through **When done**.
- **Wait** pauses for some time, until a date, or until a time of day. It can wait for up to 30 days.
- **Ask for approval** asks people in their inbox and waits for the answer. The question also stands under **Your work**, **Approvals**.

Under **More settings** you decide what happens if a step fails: stop, go on anyway, or go on through its own way out, **On error**.

## Call a web address

**Call a web address** talks to any API or web service. It has two ways on from the start: **Success** for every status code from 200 to 299, and **Failed** for everything else, also when no answer comes. If no step follows **Failed**, the run stops there with an error.

For other ways, choose **Add status code**. The first one that fits is taken.

| You enter  | It fits                      |
| ---------- | ---------------------------- |
| `404`      | Only 404                     |
| `4**`      | Every code from 400 to 499   |
| `*04`      | 204, 304, 404, 504 and so on |
| `404, 410` | 404 and 410                  |

Later steps can use the status, the headers and the data of the answer, and after **Failed** also the reason.

## Send a request

**Send a request** fills in a form of a department and sends it. Choose the request type, and its questions appear in the settings of the step. Answer them there or use values from earlier steps. Unless you choose a person under **For whom**, the request comes from **Automation** itself, and the owner of the automation follows it and answers questions about it. It is approved and worked on like any other. An automation can send only what its owner can send, and it cannot add files.

## Whose name it shows

What an automation creates or changes comes from **Automation**, not from a person. Every step that leaves a name behind has the setting **Shown as**. There you can choose the owner of the automation or whoever started it by hand instead. A comment then says that an automation wrote it.

The name changes nothing about permissions, and the audit log always names the owner.

## Work in Slack, Teams, Google, Microsoft 365 and other services

Open **Connections** beside the list of automations and choose **Add connection**.

- **Slack and Teams**: enter the webhook address of the channel.
- **Google and Microsoft 365**: sign in with your own account in the window that opens. Automations then add rows to a sheet or events to a calendar in your name.
- **Any other service**: enter the servers it runs on, and the token, key or password it gave you.

Choose who can use the connection: only you, or everybody who manages automations in a department or the organization. Then add a step such as **Write in Slack** or **Call a web address** and choose the connection there. A connection can also be added right in the step.

A secret is stored encrypted, goes only to the servers of its connection, and cannot be read again by anyone. **Check now** in the menu of a connection shows whether it still works.

## What admins decide

Under **Settings**, **Automations**, admins choose for the whole organization whether steps may work with other services, email people outside and run scripts. Scripts are off at first. A script is a short piece of JavaScript that works with the data of its step and reaches no files and no network.

To let people sign in at Google or Microsoft 365, the organization needs an app of its own there. The same page has the fields for it and the callback address that the app needs. Steps with AI use the connection chosen for automations in the **AI** settings.

## Start from another program

Choose **Webhook** as the start. The step shows an address, and any program that calls it with a POST request starts the automation. What it sends is available as **Data**. Whoever knows the address can use it, so share it with care. Up to 60 calls a minute are accepted.

## Good to know

- An automation can do only what the person who published it may do. If that person leaves, it is paused until somebody else publishes it.
- After ten failures in a row an automation is paused, and its owner is told.
- Automations can start each other. After ten in a row, or after 200 runs that one change led to, the chain stops, so that none of them runs forever.
- An automation can ask people for an approval, but it never decides about a request.
- Private notes and private data stay private. A notice about a task or request reaches only people who can open it.
