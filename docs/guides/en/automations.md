# Automations

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="../../images/screens/automation-en-dark.webp">
  <img src="../../images/screens/automation-en-light.webp" alt="Automations">
</picture>

## Create an automation

![Create an automation](../../images/clips/automations-en.gif)

When something happens, an automation does the steps you chose. For example, when a request is approved, it makes three tasks and tells whoever takes over.

1. Open **Automations** in the sidebar and choose **New automation**. Pick the place it is for, then an example or **Start from nothing**.
2. Choose what starts it. Add steps with **+** and fill in the settings of each one. Type “{” in a text to use a value from an earlier step.
3. Choose **Test** to see what would happen. Nothing is changed or sent.
4. Choose **Publish**. The automation runs with your access from now on.

You need permission to manage automations in the project, or the settings of the department.

## Change the steps of an automation

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="../../../apps/web/public/help/edit-an-automation-en-dark.webp">
  <img src="../../../apps/web/public/help/edit-an-automation-en-light.webp" alt="Change the steps of an automation">
</picture>

Open the automation and select a step to change its settings. Select it with the right mouse button for everything else:

- **Rename**, **Test step** or **Add a step after this one**
- **Cut**, **Copy** and **Duplicate**, also from one automation to another
- **Switch off**, so that runs go past it
- **Delete**

A line has its own menu, which adds a step in between or removes the line. On the empty canvas you find **Paste here**, **Tidy up** and **Undo**.

To change several steps at once, hold Shift and draw a frame around them. Ctrl+C, Ctrl+V and the other usual keys work too.

Without a mouse, **More** in the settings of a step has the same choices.

## Let an automation send a request

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="../../../apps/web/public/help/send-requests-automatically-en-dark.webp">
  <img src="../../../apps/web/public/help/send-requests-automatically-en-light.webp" alt="Let an automation send a request">
</picture>

1. Open **Automations** and add the step **Send a request**.
2. Choose the request type. The questions of its form appear below it.
3. Enter a title and answer the questions. Type “{” to use a value from an earlier step, such as the title of the task that started it.
4. Under **For whom**, choose who the request is for. Leave it empty for a request from **Automation** itself. The owner of the automation then follows it.

The request then goes the usual way, with the same approvals. An automation can send only what its owner can send, and no files.

For a request that comes back every month, let the automation start **On a schedule**.

## Choose whose name an automation shows

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="../../../apps/web/public/help/who-an-automation-writes-as-en-dark.webp">
  <img src="../../../apps/web/public/help/who-an-automation-writes-as-en-light.webp" alt="Choose whose name an automation shows">
</picture>

What an automation creates or changes comes from **Automation**: comments, tasks, requests and questions for approval.

To show a person instead, open the step and choose under **Shown as**:

- **Automation**, the usual choice
- **The owner of this automation**
- **Whoever started it**, for a run that someone started by hand

Other people cannot be chosen, so nobody seems to have written what they have not. A comment under the name of a person says that an automation wrote it.

The name changes nothing about permissions. An automation can still do only what its owner can do.

To find what automations created, filter tasks by **Created by** and choose **Automation**.

## Call a web address and go on by its answer

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="../../../apps/web/public/help/call-a-web-address-en-dark.webp">
  <img src="../../../apps/web/public/help/call-a-web-address-en-light.webp" alt="Call a web address and go on by its answer">
</picture>

Add the step **Call a web address** to an automation. Enter the address and what to send. Choose a connection if a key is needed.

The step has two ways on:

- **Success**, for every status code from 200 to 299
- **Failed**, for everything else, also when no answer comes

For other ways, choose **Add status code** and enter a code such as 404. A star is any digit: 4\** means 400 to 499, and *04 means 404, 504 and so on. Put commas between several codes. The first that fits is taken.

Later steps can use the status, the answer and, after **Failed**, the reason. If no step follows **Failed**, the run stops there with an error.

## See what an automation did

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="../../../apps/web/public/help/see-what-an-automation-did-en-dark.webp">
  <img src="../../../apps/web/public/help/see-what-an-automation-did-en-light.webp" alt="See what an automation did">
</picture>

1. Open **Automations** and choose the automation. Its row already shows how it ended last time.
2. Choose **Runs** and select one. The canvas shows which way it went and where it failed.
3. Select a step and open **Input** or **Output** to see what it received and gave. **Back to editing** returns to the draft.

After several failures in a row the automation is paused. Turn it on again once the problem is fixed. If the person it runs for has left, somebody else has to publish it.

## Connect Slack, Teams, Google or another service

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="../../../apps/web/public/help/connect-another-service-en-dark.webp">
  <img src="../../../apps/web/public/help/connect-another-service-en-light.webp" alt="Connect Slack, Teams, Google or another service">
</picture>

1. Open **Automations** and then **Connections**. Choose **Add connection** and pick the service.
2. For Slack and Teams, enter the webhook address of the channel. For Google and Microsoft 365, sign in with your own account in the window that opens. Other services give you a key, a token or a password.
3. Choose who can use it: only you, or everybody who manages automations in a department or the organization.
4. In an automation, add a step such as **Write in Slack** and choose the connection there.

A secret is stored encrypted and nobody can read it again. If a service stops answering, **Check now** in the menu of the connection says why.

## Work that repeats by itself

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="../../../apps/web/public/help/repeating-work-en-dark.webp">
  <img src="../../../apps/web/public/help/repeating-work-en-light.webp" alt="Work that repeats by itself">
</picture>

Open **Automations**, then **Repeating work**. The page lists your own schedules. If you manage a project, choose it to see all schedules there.

To start one, choose **Repeats** in the properties of a work item, or **Repeat** in the menu of a template.

Use the switch to pause a schedule. **Stop repeating** ends it and keeps the work already created.

[All guides](README.md)
