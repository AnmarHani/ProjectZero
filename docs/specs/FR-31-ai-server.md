---
name: fr-31-ai-server
description: "Use our own AI server, such as llama.cpp, for AI writing help"
project: ClickUp
type: spec
status: validated
priority: should
requires: [FR-02, FR-06]
---

# FR-31: Our own AI server

**Story:** As an org admin, I want to enter the address of our own AI server in the admin page, so that people get AI writing help without our text leaving our network.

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

## Edge cases

- The server is off, slow or still loading its model: the person sees a plain message, can try again, and keeps their text.
- The chosen model is removed from the server: AI help reports it, and the admin page marks the model as missing.
- The text is too long for the model: the person is told to select less text.
- The answer contains HTML or links to images: it is cleaned before it is shown, so opening it loads nothing from outside.
- The server redirects to another address: the redirect is refused.
- A model writes out its reasoning before the answer: only the answer is shown.
