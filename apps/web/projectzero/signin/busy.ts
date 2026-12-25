// SPDX-License-Identifier: AGPL-3.0-only

/** Whether the server took no more questions from this network for now. A whole office can share one limit. */
export const isBusy = (error: unknown) =>
  (error as { response?: { status?: number } } | undefined)?.response?.status === 429;

/** Asks again after some seconds while the server is busy. They differ, so that an office does not come back at once. */
export async function whenFree<T>(ask: () => Promise<T>, seconds = () => 5 + Math.random() * 5): Promise<T> {
  for (;;) {
    try {
      // oxlint-disable-next-line no-await-in-loop
      return await ask();
    } catch (error) {
      if (!isBusy(error)) throw error;
      // oxlint-disable-next-line no-await-in-loop
      await new Promise((resolve) => setTimeout(resolve, seconds() * 1000));
    }
  }
}
