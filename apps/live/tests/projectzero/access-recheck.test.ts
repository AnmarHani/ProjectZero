// SPDX-License-Identifier: AGPL-3.0-only

import type { Connection, Hocuspocus, onConfigurePayload, onDestroyPayload } from "@hocuspocus/server";
import { Document } from "@hocuspocus/server";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { AppError } from "@/lib/errors";

const mocks = vi.hoisted(() => ({ getPageAccess: vi.fn() }));
vi.mock("@/services/user.service", () => ({
  UserService: class {
    getPageAccess = mocks.getPageAccess;
  },
}));

const { accessRecheck } = await import("@/projectzero/access-recheck");

const PAGE = "5f1c1f5e-0000-4000-8000-000000000001";
const MINUTE = 60_000;
const answer = (read_only: boolean) => Promise.resolve({ project_id: "p", read_only });
const refusal = (statusCode?: number) => Promise.reject(new AppError("no", { statusCode }));

/** A page in memory, with connections as Hocuspocus has them. */
function open(...cookies: string[]) {
  const document = new Document(PAGE);
  const connections = cookies.map((cookie) => {
    const connection = {
      context: { cookie, workspaceSlug: "org" },
      document,
      readOnly: false,
      webSocket: {},
      send: vi.fn(),
      close: vi.fn(() => document.removeConnection(connection as unknown as Connection)),
    };
    document.addConnection(connection as unknown as Connection);
    return connection;
  });
  return { instance: { documents: new Map([[PAGE, document]]) } as unknown as Hocuspocus, document, connections };
}

describe("accessRecheck", () => {
  let recheck: ReturnType<typeof accessRecheck>;
  const start = (instance: Hocuspocus) => recheck.onConfigure?.({ instance } as onConfigurePayload);

  beforeEach(() => {
    vi.useFakeTimers();
    mocks.getPageAccess.mockReset();
    recheck = accessRecheck();
  });
  afterEach(async () => {
    await recheck.onDestroy?.({} as onDestroyPayload);
    vi.useRealTimers();
  });

  it("asks with the person's own session and leaves an allowed connection open", async () => {
    const { instance, connections } = open("sara");
    mocks.getPageAccess.mockImplementation(() => answer(false));
    await start(instance);
    await vi.advanceTimersByTimeAsync(3 * MINUTE);
    expect(mocks.getPageAccess).toHaveBeenCalledTimes(3);
    expect(mocks.getPageAccess).toHaveBeenCalledWith("sara", "org", PAGE, "view");
    expect(connections[0].close).not.toHaveBeenCalled();
  });

  it.each([401, 403, 404])("closes the connection within a minute after a %i", async (status) => {
    const { instance, connections } = open("sara");
    mocks.getPageAccess.mockImplementation(() => refusal(status));
    await start(instance);
    await vi.advanceTimersByTimeAsync(MINUTE);
    expect(connections[0].close).toHaveBeenCalledWith(expect.objectContaining({ reason: "access-ended" }));
  });

  it("treats the connections to one page separately, and the closed one receives nothing more", async () => {
    const { instance, document, connections } = open("left", "stays");
    mocks.getPageAccess.mockImplementation((cookie: string) => (cookie === "left" ? refusal(404) : answer(false)));
    await start(instance);
    await vi.advanceTimersByTimeAsync(MINUTE);
    const [left, stays] = connections;
    expect(left.close).toHaveBeenCalledOnce();
    expect(stays.close).not.toHaveBeenCalled();
    document.getText("content").insert(0, "written later");
    expect(stays.send).toHaveBeenCalled();
    expect(left.send).not.toHaveBeenCalled();
  });

  it("follows a change between writing and reading only", async () => {
    const { instance, connections } = open("sara");
    await start(instance);
    mocks.getPageAccess.mockImplementation(() => answer(true));
    await vi.advanceTimersByTimeAsync(MINUTE);
    expect(connections[0].readOnly).toBe(true);
    mocks.getPageAccess.mockImplementation(() => answer(false));
    await vi.advanceTimersByTimeAsync(MINUTE);
    expect(connections[0].readOnly).toBe(false);
  });

  it("closes after five calls in a row without an answer, and an answer starts the count again", async () => {
    const { instance, connections } = open("sara");
    await start(instance);
    mocks.getPageAccess.mockImplementation(() => refusal(502));
    await vi.advanceTimersByTimeAsync(4 * MINUTE);
    mocks.getPageAccess.mockImplementationOnce(() => answer(false));
    await vi.advanceTimersByTimeAsync(5 * MINUTE);
    expect(connections[0].close).not.toHaveBeenCalled();
    await vi.advanceTimersByTimeAsync(MINUTE);
    expect(connections[0].close).toHaveBeenCalledOnce();
  });

  it("stops asking after the shutdown", async () => {
    const { instance } = open("sara");
    await start(instance);
    await recheck.onDestroy?.({} as onDestroyPayload);
    await vi.advanceTimersByTimeAsync(MINUTE);
    expect(mocks.getPageAccess).not.toHaveBeenCalled();
  });
});
