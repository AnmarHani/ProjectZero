// SPDX-License-Identifier: AGPL-3.0-only

import assert from "node:assert/strict";
import { describe, it } from "node:test";
import type { TGrantRow } from "@/projectzero/services/access.service";
import type { TMe } from "@/projectzero/services/me.service";
import {
  assignableDefaultRoles,
  canDecideAt,
  defaultAddToDepartment,
  defaultRoleId,
  groupGrantRows,
  holdsRequestTypes,
  leadKeyOf,
  missingPermissionLabels,
  parentPlaceOf,
  placeOf,
  refusalMessage,
  rowKey,
  singlePersonOf,
  splitDefaultGrant,
} from "./helpers";

const baseMe: TMe = {
  id: "u1",
  permissions: {
    organization: [],
    departments: { d1: ["dept.access.grant"] },
    folders: { f1: ["dept.access.grant"] },
    projects: { p1: ["project.access.grant"] },
    types: { t1: ["dept.access.grant"] },
  },
  departments: [],
  settings_pages: [],
  working_days: [0, 1, 2, 3, 6],
  general_editable: false,
  members_manage: false,
};

const makeRow = (overrides: Partial<TGrantRow>): TGrantRow => ({
  id: "g",
  role: { id: "r1", key: "reader", name: { en: "Reader", ar: "قارئ", label: "Reader" } },
  audience: [{ kind: "person", id: "u1", label: "Survey" }],
  source: { kind: "here", place: null, step: null },
  can_change: true,
  opens_requests: true,
  by: null,
  since: null,
  ...overrides,
});

describe("people-and-roles helpers", () => {
  it("builds the API place object for every kind", () => {
    assert.deepEqual(placeOf({ kind: "organization" }), { organization: true });
    assert.deepEqual(placeOf({ kind: "department", id: "d1" }), { department: "d1" });
    assert.deepEqual(placeOf({ kind: "folder", id: "f1" }), { folder: "f1" });
    assert.deepEqual(placeOf({ kind: "project", id: "p1" }), { project: "p1" });
    assert.deepEqual(placeOf({ kind: "type", id: "t1" }), { type: "t1" });
  });

  it("checks whether the caller may decide at each place kind", () => {
    assert.equal(canDecideAt(undefined, { kind: "organization" }), false);
    assert.equal(canDecideAt(baseMe, { kind: "organization" }), false);
    assert.equal(canDecideAt(baseMe, { kind: "department", id: "d1" }), true);
    assert.equal(canDecideAt(baseMe, { kind: "department", id: "d2" }), false);
    assert.equal(canDecideAt(baseMe, { kind: "folder", id: "f1" }), true);
    assert.equal(canDecideAt(baseMe, { kind: "project", id: "p1" }), true);
    assert.equal(canDecideAt(baseMe, { kind: "type", id: "t1" }), true);

    const admin: TMe = {
      ...baseMe,
      permissions: { organization: ["org.access.manage"], departments: {}, folders: {}, projects: {}, types: {} },
    };
    assert.equal(canDecideAt(admin, { kind: "organization" }), true);
    assert.equal(canDecideAt(admin, { kind: "project", id: "any" }), true);
  });

  it("picks parent place and lead sentence keys accurately", () => {
    assert.equal(parentPlaceOf([{ kind: "organization", label: "Northwind" }]), null);
    assert.equal(parentPlaceOf([{ kind: "department", id: "d1", label: "" }]), null);
    const dept = { kind: "department" as const, id: "d1", label: "IT" };
    assert.deepEqual(parentPlaceOf([dept]), dept);

    assert.equal(leadKeyOf({ kind: "folder", id: "f1" }, dept), "folder_in");
    assert.equal(leadKeyOf({ kind: "folder", id: "f1" }, null), "folder");
    assert.equal(leadKeyOf({ kind: "project", id: "p1", displayKind: "list" }, dept), "list_in");
    assert.equal(leadKeyOf({ kind: "project", id: "p1", displayKind: "list" }, null), "list");
    assert.equal(leadKeyOf({ kind: "project", id: "p1" }, null), "project");
    assert.equal(leadKeyOf({ kind: "type", id: "t1" }, dept), "type_in");
    assert.equal(leadKeyOf({ kind: "department", id: "d1" }, null), "department");
  });

  it("identifies places that hold request types", () => {
    assert.equal(holdsRequestTypes("department"), true);
    assert.equal(holdsRequestTypes("folder", "department"), true);
    assert.equal(holdsRequestTypes("folder", "organization"), false);
    assert.equal(holdsRequestTypes("type"), true);
    assert.equal(holdsRequestTypes("project"), false);
    assert.equal(holdsRequestTypes("organization"), false);
  });

  it("prefers reader as the default role", () => {
    const roles = [
      { id: "r1", key: "requester", name: { en: "Requester", ar: "", label: "Requester" }, meaning: "Send" },
      { id: "r2", key: "reader", name: { en: "Reader", ar: "", label: "Reader" }, meaning: "Read" },
    ];
    assert.equal(defaultRoleId(roles), "r2");
    assert.equal(defaultRoleId([roles[0]]), "r1");
    assert.equal(defaultRoleId([]), null);
  });

  it("builds stable keys and detects single-person rows", () => {
    const stepRow: TGrantRow = {
      id: null,
      role: { id: "a", key: "approver", name: { en: "Approver", ar: "", label: "Approver" } },
      audience: [{ kind: "relation", id: null, label: "Requester's manager" }],
      source: { kind: "step", place: null, step: { number: 2, name: { en: "Budget", ar: "", label: "Budget" } } },
      can_change: false,
      opens_requests: true,
      by: null,
      since: null,
    };
    assert.equal(rowKey(stepRow), "step:2:approver:relation:Requester's manager");
    assert.equal(singlePersonOf(stepRow), null);
    const program = { kind: "person" as const, id: "a1", label: "Nightly import", service_account: true };
    assert.equal(singlePersonOf(makeRow({ audience: [program] })), null);

    const personRow: TGrantRow = {
      ...stepRow,
      id: "g1",
      audience: [{ kind: "person", id: "u2", label: "Huda" }],
    };
    assert.equal(rowKey(personRow), "g1");
    assert.deepEqual(singlePersonOf(personRow), { kind: "person", id: "u2", label: "Huda" });
  });

  it("formats missing permissions on cannot_grant_more_than_you_hold refusals", () => {
    const dict: Record<string, string> = {
      "pz-roles:permission.dept.requests.read_all": "Read every request",
    };
    const tr = (key: string) => dict[key] ?? key;
    const err = {
      code: "cannot_grant_more_than_you_hold",
      message: "You cannot give a role that holds more than yours.",
      details: { permissions: ["dept.requests.read_all", "unknown.key"] },
    };
    assert.deepEqual(missingPermissionLabels(err, tr), ["Read every request", "unknown.key"]);
    assert.equal(
      refusalMessage(err, "Fallback", tr, (p) => `Missing: ${p}`),
      "You cannot give a role that holds more than yours. Missing: Read every request, unknown.key"
    );
    assert.equal(
      refusalMessage(
        { code: "last_manager", message: "A place needs a manager.", details: {} },
        "Fallback",
        tr,
        (p) => p
      ),
      "A place needs a manager."
    );
  });

  it("groups multiple roles for the same entity onto one row preserving order and detail counts", () => {
    const rows: TGrantRow[] = [
      makeRow({ id: "g1", role: { id: "rm", key: "manager", name: { en: "Manager", ar: "", label: "Manager" } } }),
      makeRow({
        id: "g2",
        audience: [{ kind: "department", id: "d1", label: "HR", detail: 0 }],
        source: { kind: "default", place: null, step: null },
        opens_requests: false,
      }),
      makeRow({
        id: "g3",
        role: { id: "ra", key: "admin", name: { en: "Admin", ar: "", label: "Admin" } },
        source: { kind: "above", place: { kind: "organization", label: "The whole organization" }, step: null },
        can_change: false,
        opens_requests: false,
      }),
      makeRow({
        id: "g4",
        role: { id: "rr", key: "resolver", name: { en: "Resolver", ar: "", label: "Resolver" } },
        audience: [{ kind: "team", id: "t1", label: "Service desk", detail: 4 }],
      }),
    ];
    const grouped = groupGrantRows(rows);
    assert.equal(grouped.length, 3);
    assert.equal(grouped[0].key, "person:u1");
    assert.deepEqual(
      grouped[0].grants.map((g) => g.id),
      ["g1", "g3"]
    );
    assert.equal(grouped[0].hasDefault, false);
    assert.equal(grouped[1].key, "department:d1");
    assert.equal(grouped[1].hasDefault, true);
    assert.equal(grouped[1].audience[0].detail, 0);
    assert.equal(grouped[2].key, "team:t1");
  });

  it("splits default grant, filters admin out of default roles, and picks default member checkbox state", () => {
    const def = makeRow({ id: "g-def", source: { kind: "default", place: null, step: null } });
    const here = makeRow({ id: "g-here" });
    const { defaultGrant, rest } = splitDefaultGrant([here, def]);
    assert.equal(defaultGrant?.id, "g-def");
    assert.deepEqual(
      rest.map((r) => r.id),
      ["g-here"]
    );
    assert.equal(splitDefaultGrant([here]).defaultGrant, null);

    const roles = [
      { id: "ro", key: "owner", name: { en: "Owner", ar: "", label: "Owner" }, meaning: "" },
      { id: "ra", key: "admin", name: { en: "Admin", ar: "", label: "Admin" }, meaning: "" },
      { id: "rr", key: "reader", name: { en: "Reader", ar: "", label: "Reader" }, meaning: "" },
    ];
    assert.deepEqual(
      assignableDefaultRoles(roles).map((r) => r.key),
      ["reader"]
    );

    assert.equal(defaultAddToDepartment("manager"), true);
    assert.equal(defaultAddToDepartment("maintainer"), true);
    assert.equal(defaultAddToDepartment("editor"), true);
    assert.equal(defaultAddToDepartment("resolver"), true);
    assert.equal(defaultAddToDepartment(null), true);
    assert.equal(defaultAddToDepartment("requester"), false);
    assert.equal(defaultAddToDepartment("reader"), false);
  });
});
