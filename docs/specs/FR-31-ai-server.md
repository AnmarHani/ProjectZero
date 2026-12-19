---
name: fr-31-ai-server
description: "Two-view multi-provider AI settings with saved connections and per-type routing"
project: ClickUp
type: spec
status: validated
priority: should
requires: [FR-02, FR-06]
---

# FR-31: Our own AI servers & routing

**Story:** As an org admin, I want to configure one or more OpenAI-compatible AI servers (such as llama.cpp, Ollama, vLLM, or LM Studio) and choose which model handles chat, writing/translation, and automation actions, so that every AI feature uses the right model without text leaving our network unless we explicitly choose an external endpoint.

## Acceptance criteria

- **FR-31.1** The system shall let org admins set the address of any server that offers the OpenAI-compatible API, such as llama.cpp, Ollama, vLLM or LM Studio.
- **FR-31.2** The system shall accept a server that needs no API key.
- **FR-31.3** WHEN an address is entered, the system shall list the models that server reports and let the admin choose one, or type a name if the server does not report any.
- **FR-31.4** The system shall send a short test on request and show the result, or the reason it failed, in plain words.
- **FR-31.5** WHEN the settings are saved, the system shall use them without a restart.
- **FR-31.6** The system shall store the API key encrypted and shall never show it again or send it back to a browser.
- **FR-31.7** WHILE a server is set and AI is switched on, the system shall offer AI help when writing a work item description and when editing a page, in English and Arabic.
- **FR-31.8** WHILE no server is set or AI is switched off, the system shall hide every AI button.
- **FR-31.9** The system shall send the AI server only the text the person is working on and their instruction, and only after they press an AI button.
- **FR-31.10** The system shall put an AI answer into a work item or page only after the person accepts it.
- **FR-31.11** The system shall record changes to these settings in the audit log, and shall not record the text people send or the answers.
- **FR-31.12** WHEN the server address changes, the system shall delete the stored API key and ask for it again, so the old key is never sent to a new server.
- **FR-31.13** IF the address is on the public internet, THEN the system shall warn the admin that text will leave the organization, before saving.
- **FR-31.14** The system shall show the answer as it is being written and let the person stop it.

### Two-view multi-provider AI settings & routing (v2.5)

- **FR-31.15** **View 1 — AI Connections:** The system shall let org admins save multiple named AI connections across provider types (**OpenAI-compatible / llama.cpp / Ollama / vLLM / LM Studio**, **OpenAI**, **Anthropic**, and **Google Gemini**). Each connection stores its provider type, base URL, optional encrypted API key (never displayed again or sent back to a browser), model selector or name, live Test button, and public-internet warning when traffic leaves the local network. Saved connections do not have to be assigned to an AI type.
- **FR-31.16** **View 2 — AI Types & Assignment:** The system shall let org admins independently assign a saved connection (or **Off**) to each of four AI capability types, each shown with a plain English and Arabic title and description of what it is and does, and backed by its own role-specific built-in system prompt (plus optional organization extra instructions):
  - **Chat & Assistant (`chat`)** — Q&A, work search/filtering, and optional actions (`FR-34`), with an **`Allow agentic actions`** toggle (ON = can propose and run user-confirmed actions; OFF = read-only chat/Q&A only).
  - **Text & Translations (`text`)** — Rewriting, summarizing, and English ↔ Arabic form translation (`FR-31`, `FR-07.9`).
  - **Automation Playbooks (`actions`)** — Plain text, structured JSON, and classification AI steps inside playbooks (`FR-17`).
  - **Dashboards Builder (`dashboards`)** — Natural-language dashboard and widget generation (`FR-20.20`).
- **FR-31.17** The AI Types & Assignment view shall offer a one-click **"Assign one model to all"** control so organizations with a single local model can assign all four types at once, while organizations with multiple models can route specialized models per type.
- **FR-31.18** An AI Action block inside an automation playbook (`FR-17.13`) may override the **Automation Playbooks** default by selecting any saved AI connection.
- **FR-31.19** Deleting a saved AI connection that is assigned to an AI type or referenced by an automation playbook shall warn the admin and show where it is used before allowing removal (or switching the assignment first).
- **FR-31.20** WHILE the **`chat`** AI type has **`Allow agentic actions`** turned off, the assistant shall operate in read-only Q&A/search mode and shall not propose or execute write actions.
- **FR-31.21** Each AI type's provider adapter shall normalize streaming, structured output, reasoning stripping, timeouts, and error messages so swapping providers requires no changes in calling features.
- **FR-31.22** Changing connections, assignments, extra instructions, or the `Allow agentic actions` toggle shall be recorded in the audit log without logging prompts, keys, or AI answers.

## Edge cases

- The server is off, slow or still loading its model: the person sees a plain message, can try again, and keeps their text.
- The chosen model is removed from the server: AI help reports it, and the admin page marks the model as missing.
- The text is too long for the model: the person is told to select less text.
- The answer contains HTML or links to images: it is cleaned before it is shown, so opening it loads nothing from outside.
- The server redirects to another address: the redirect is refused.
- A model writes out its reasoning before the answer: only the answer is shown.
- One purpose's dedicated connection goes offline while another connection is healthy: only the affected feature reports the outage; other AI purposes keep working.
