---
name: fr-23-pdf
description: "PDF reports"
project: ClickUp
type: spec
status: validated
priority: must
requires: [FR-21, FR-22]
---

# FR-23: PDF reports

**Story:** As a project manager, I want a polished PDF, so that I can send clients a plan and progress update.

## Acceptance criteria

- **FR-23.1** The system shall create a plan report (milestones, timeline, tasks) and a progress report (status, completed, upcoming, risks, chosen dashboard cards).
- **FR-23.2** The system shall let the project manager choose sections, dates, language, client logo and which fields to include.
- **FR-23.3** The system shall show a preview, and shall leave out private notes, costs and people's names unless they are chosen.
- **FR-23.4** Reports shall use the organization's branding, and support A4 and Letter in portrait and landscape.
- **FR-23.5** The system shall keep each created report with who made it and when.
- **FR-23.6** The system shall prepare reports in the background and notify the person when ready.

## Edge cases

- A long timeline splits across pages with the task names repeated.
- Arabic reports run right to left with joined letters.
