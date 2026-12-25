// Copyright (c) 2023-present Plane Software, Inc. and contributors
// SPDX-License-Identifier: AGPL-3.0-only
// See the LICENSE file for details.

import { PzApiService } from "@/projectzero/services/pz-api.service";

type ActionItem = { id: string; text: string };

export type NotesDraft = {
  revision: number;
  description: string;
  agenda: string;
  outcomes: string;
  actions: ActionItem[];
};

export type SavedNotes = Omit<NotesDraft, "actions"> & {
  meeting_id: string;
  can_edit: boolean;
  actions: (ActionItem & { converted: boolean; task: { id: string; ref: string } | null })[];
  destinations: { id: string; name: string }[];
};

export type FollowUpDraft = { project_id: string; title: string; description: string };

class MeetingNotesService extends PzApiService {
  read = (id: string) => this.call<SavedNotes>("get", `/meetings/${id}/notes/`);
  readFromItem = (itemId: string) => this.call<SavedNotes>("get", `/items/${itemId}/meeting/notes/`);
  save = (id: string, notes: NotesDraft) => this.call<SavedNotes>("put", `/meetings/${id}/notes/`, notes);
  convert = (id: string, actionId: string, task: FollowUpDraft) =>
    this.call<SavedNotes>("post", `/meetings/${id}/notes/actions/${actionId}/task/`, task);
}

export const meetingNotesService = new MeetingNotesService();
