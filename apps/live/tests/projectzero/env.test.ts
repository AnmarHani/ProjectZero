// SPDX-License-Identifier: AGPL-3.0-only

import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

// Without the `.env` of this folder.
vi.mock("dotenv", () => ({ config: vi.fn() }));

/** Reads the settings as the server does when it starts. Returns whether it goes on, and what it says. */
async function start(key: string | undefined) {
  vi.stubEnv("LIVE_SERVER_SECRET_KEY", key);
  const exit = vi.spyOn(process, "exit").mockImplementation((() => undefined) as never);
  const said = vi.spyOn(console, "error").mockImplementation(() => undefined);
  await import("@/env");
  return { starts: exit.mock.calls.length === 0, said: said.mock.calls.flat().join(" ") };
}

describe("The key that the realtime server shares with the API", () => {
  beforeEach(() => {
    vi.resetModules();
    vi.stubEnv("API_BASE_URL", "http://api:8000");
  });
  afterEach(() => {
    vi.unstubAllEnvs();
    vi.restoreAllMocks();
  });

  it.each([undefined, "", " ", "secret-key"])("is not %j", async (key) => {
    const { starts, said } = await start(key);
    expect(starts).toBe(false);
    expect(said).toContain("LIVE_SERVER_SECRET_KEY");
    expect(said).not.toContain("secret-key");
  });

  it("is one of its own", async () => {
    expect((await start("own")).starts).toBe(true);
  });
});
