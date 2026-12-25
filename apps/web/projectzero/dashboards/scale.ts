// SPDX-License-Identifier: AGPL-3.0-only

/** The next round number: 1, 2, 2.5 or 5 times a power of ten. Nobody finishes half a task, so some must be whole. */
function roundUp(value: number, isWhole: boolean): number {
  const power = 10 ** Math.floor(Math.log10(value));
  const steps = [1, 2, 2.5, 5, 10].map((step) => step * power);
  return steps.find((step) => step >= value * (1 - 1e-9) && (!isWhole || Number.isInteger(step))) ?? 1;
}

/** The axis of a chart: its lines from bottom to top, and where a value stands between them, from 0 to 1. */
export function axisOf(values: (number | null)[], isWhole: boolean) {
  const present = values.filter((value): value is number => value !== null && Number.isFinite(value));
  const top = Math.max(0, ...present);
  const bottom = Math.min(0, ...present);
  const by = roundUp((top - bottom) / 3 || 1, isWhole);
  const from = Math.floor(bottom / by + 1e-9) * by;
  const to = Math.max(from + by, Math.ceil(top / by - 1e-9) * by);
  const lines = Array.from({ length: Math.round((to - from) / by) + 1 }, (_, index) => from + index * by);
  return { lines, at: (value: number) => (value - from) / (to - from) };
}

/** Every how many steps a name has room below the chart, so that none is cut and none touches the next. */
export function everyNth(names: string[], width: number): number {
  if (!names.length || width <= 0) return 1;
  const room = width / names.length;
  const longest = Math.max(...names.map((name) => name.length)) * 6.5 + 10;
  return Math.max(1, Math.ceil(longest / room));
}

/** The lines through the points, one for each stretch without a gap, in a box of 100 by 100. */
export function paths(shares: (number | null)[]): string[] {
  const found: string[] = [];
  let open = "";
  shares.forEach((share, index) => {
    if (share === null) {
      if (open) found.push(open);
      open = "";
      return;
    }
    const x = ((index + 0.5) / shares.length) * 100;
    open += `${open ? "L" : "M"}${x.toFixed(2)} ${(100 - share * 100).toFixed(2)}`;
  });
  return open ? [...found, open] : found;
}
