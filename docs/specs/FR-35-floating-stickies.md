---
name: fr-35-floating-stickies
description: "Stickies that float over every page"
project: ClickUp
type: spec
status: validated
priority: should
requires: []
---

# FR-35: Floating stickies

**Story:** As an employee, I want to pin a sticky so that it stays in front of me on every page, so that I can read and copy from it while I work.

Asked for by the owner on 2026-12-17: "stickies are so important, they are personal level only.. and you can pin it and float it anywhere in the app, it overlays anything, there is a drag and drop indicator and sizing". Plane's stickies are extended, not rebuilt.

## Acceptance criteria

- **FR-35.1** A sticky shall belong to one person. Nobody else shall see it or that it exists.
- **FR-35.2** The system shall let a person pin a sticky. A pinned sticky shall float over every page, also over open panels and windows, and shall stay while the person moves between pages, reloads, or signs in on another computer.
- **FR-35.3** A pinned sticky shall not be in the list of the Stickies page. WHEN it is unpinned, it shall go back to its place in that list.
- **FR-35.4** The system shall let the person drag a floating sticky anywhere in the window. WHILE it is dragged, an outline shall show where it will land, and it shall snap to the edges and corners of the window and to other floating stickies unless Alt is held.
- **FR-35.5** The system shall let the person change the size of a floating sticky between 180 by 120 pixels and 80 percent of the window.
- **FR-35.6** A floating sticky shall never leave the window, also when the window gets smaller.
- **FR-35.7** The system shall let the person fold a floating sticky to its first line and open it again.
- **FR-35.8** The system shall let the person hide all floating stickies and show them again, and the Stickies page shall say how many are floating.
- **FR-35.9** Typing in a floating sticky or moving it shall never close the window below it.
- **FR-35.10** Everything that can be done by dragging shall also be possible from the keyboard and from a menu.
- **FR-35.11** A person shall have at most 10 pinned stickies at a time.
- **FR-35.12** WHILE the window is narrower than 768 px, nothing shall float: pinned stickies shall be first in the list, marked as pinned.
- **FR-35.13** WHEN the person signs out, floating stickies shall leave the screen at once.

## Edge cases

- The sticky touched last is on top of the others.
- Two tabs change the same sticky: the last change wins.
- A place that cannot be saved goes back to where it was and says so.
- In Arabic the sticky stays at the same place on the screen; only its content turns.
- Deleting a pinned sticky asks first, as for any sticky.
