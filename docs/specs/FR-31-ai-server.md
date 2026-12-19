---
name: fr-31-ai-server
description: "Multiple saved OpenAI-compatible AI connections with per-purpose default routing"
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

### Multiple AI connections & per-purpose routing (v2.3)

- **FR-31.15** The system shall let org admins save multiple named OpenAI-compatible **AI Connections** (each with its own base URL, encrypted API key, model name, connection test button, and public-internet warning). Saved connections do not have to be assigned to a purpose.
- **FR-31.16** The system shall let org admins independently assign a default AI connection for each purpose:
  - **Chat Assistant** (`FR-34`)
  - **Writing & Translations** (`FR-31`, `FR-07.9`)
  - **Automation Actions** (`FR-17`)
- **FR-31.17** WHERE a specific purpose has no dedicated connection assigned, the system shall fall back to the primary default AI connection.
- **FR-31.18** An AI Action block inside an automation playbook (`FR-17.13`) may override the **Automation Actions** default by selecting any saved AI connection.
- **FR-31.19** Deleting a saved AI connection that is assigned to a purpose or referenced by an automation playbook shall warn the admin and show where it is used before allowing removal (or switching the assignment first).

## Edge cases

- The server is off, slow or still loading its model: the person sees a plain message, can try again, and keeps their text.
- The chosen model is removed from the server: AI help reports it, and the admin page marks the model as missing.
- The text is too long for the model: the person is told to select less text.
- The answer contains HTML or links to images: it is cleaned before it is shown, so opening it loads nothing from outside.
- The server redirects to another address: the redirect is refused.
- A model writes out its reasoning before the answer: only the answer is shown.
- One purpose's dedicated connection goes offline while another connection is healthy: only the affected feature reports the outage; other AI purposes keep working.
