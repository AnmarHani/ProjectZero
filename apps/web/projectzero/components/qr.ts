// SPDX-License-Identifier: AGPL-3.0-only

/* A QR code (ISO/IEC 18004) for an address: bytes, error correction level L, sizes 1 to 20, always mask 0. Every reader
   takes any mask, so the search for the prettiest one is left out. */

/** For each size from 1: the correction bytes of a block, and the number of blocks. */
const CORRECTION = [7, 10, 15, 20, 26, 18, 20, 24, 30, 18, 20, 24, 26, 30, 22, 24, 28, 30, 28, 28];
const BLOCKS = [1, 1, 1, 1, 1, 2, 2, 2, 2, 4, 4, 4, 4, 4, 6, 6, 6, 6, 7, 8];

/** How many bytes a size holds in all, its corrections included. */
function capacity(size: number) {
  const marks = Math.floor(size / 7) + 2;
  let bits = (16 * size + 128) * size + 64;
  if (size > 1) bits -= (25 * marks - 10) * marks - 55;
  if (size > 6) bits -= 36;
  return Math.floor(bits / 8);
}

/** A product in the field of 256 elements that the corrections are calculated in. */
function times(a: number, b: number) {
  let product = 0;
  for (let bit = 7; bit >= 0; bit--) {
    product = (product << 1) ^ ((product >> 7) * 0x11d);
    if ((b >> bit) & 1) product ^= a;
  }
  return product;
}

function corrections(data: number[], count: number) {
  const divisor = [...Array.from({ length: count - 1 }, () => 0), 1];
  let root = 1;
  for (let n = 0; n < count; n++) {
    for (let at = 0; at < count; at++) divisor[at] = times(divisor[at], root) ^ (divisor[at + 1] ?? 0);
    root = times(root, 2);
  }
  const rest = Array.from({ length: count }, () => 0);
  for (const byte of data) {
    const factor = byte ^ rest.shift()!;
    rest.push(0);
    divisor.forEach((value, at) => (rest[at] ^= times(value, factor)));
  }
  return rest;
}

/** The bytes of the text with their corrections, in the order in which they are drawn. */
function codewords(text: Uint8Array, size: number) {
  const blocks = BLOCKS[size - 1];
  const count = CORRECTION[size - 1];
  const all = capacity(size);
  const room = all - blocks * count;

  const bits: number[] = [];
  const write = (value: number, length: number) => {
    for (let bit = length - 1; bit >= 0; bit--) bits.push((value >> bit) & 1);
  };
  write(4, 4);
  write(text.length, size < 10 ? 8 : 16);
  text.forEach((byte) => write(byte, 8));
  write(0, Math.min(4, room * 8 - bits.length));
  while (bits.length % 8) bits.push(0);
  const data: number[] = [];
  for (let at = 0; at < bits.length; at += 8) data.push(parseInt(bits.slice(at, at + 8).join(""), 2));
  for (let filler = 0xec; data.length < room; filler ^= 0xec ^ 0x11) data.push(filler);

  const short = Math.floor(all / blocks) - count;
  const longer = all % blocks;
  let start = 0;
  const parts = Array.from({ length: blocks }, (_, block) => {
    const end = start + short + (block >= blocks - longer ? 1 : 0);
    const part = data.slice(start, end);
    start = end;
    return { part, extra: corrections(part, count) };
  });
  const found: number[] = [];
  for (let at = 0; at <= short; at++) for (const { part } of parts) if (at < part.length) found.push(part[at]);
  for (let at = 0; at < count; at++) for (const { extra } of parts) found.push(extra[at]);
  return found;
}

/** Where the small squares stand that keep a large code straight. */
function alignment(size: number, width: number) {
  if (size === 1) return [];
  const count = Math.floor(size / 7) + 2;
  const step = Math.ceil((width - 13) / (count * 2 - 2)) * 2;
  return [6, ...Array.from({ length: count - 1 }, (_, n) => width - 7 - (count - 2 - n) * step)];
}

const bitOf = (value: number, bit: number) => ((value >> bit) & 1) === 1;

/** The rows of the code, true for a dark field, or null for a text that is too long. */
export function qrCode(text: string): boolean[][] | null {
  const bytes = new TextEncoder().encode(text);
  const size = BLOCKS.findIndex(
    (blocks, at) => capacity(at + 1) - blocks * CORRECTION[at] >= bytes.length + (at < 9 ? 2 : 3)
  );
  if (size < 0) return null;
  const version = size + 1;
  const width = version * 4 + 17;
  const rows: (boolean | undefined)[][] = Array.from({ length: width }, () =>
    Array.from({ length: width }, () => undefined)
  );
  const set = (x: number, y: number, isDark: boolean) => {
    if (x >= 0 && y >= 0 && x < width && y < width) rows[y][x] = isDark;
  };

  for (let at = 0; at < width; at++) {
    set(at, 6, at % 2 === 0);
    set(6, at, at % 2 === 0);
  }
  for (const [x, y] of [
    [3, 3],
    [width - 4, 3],
    [3, width - 4],
  ])
    for (let dy = -4; dy <= 4; dy++)
      for (let dx = -4; dx <= 4; dx++) {
        const ring = Math.max(Math.abs(dx), Math.abs(dy));
        set(x + dx, y + dy, ring !== 2 && ring !== 4);
      }
  const marks = alignment(version, width);
  for (const x of marks)
    for (const y of marks) {
      // Not where the three large squares are.
      if ((x === 6 && y === 6) || (x === 6 && y === width - 7) || (x === width - 7 && y === 6)) continue;
      for (let dy = -2; dy <= 2; dy++)
        for (let dx = -2; dx <= 2; dx++) set(x + dx, y + dy, Math.max(Math.abs(dx), Math.abs(dy)) !== 1);
    }

  // Level L with mask 0, with its own corrections, written twice.
  const format = 0x77c4;
  for (let bit = 0; bit < 15; bit++) {
    const isDark = bitOf(format, bit);
    if (bit < 6) set(8, bit, isDark);
    else if (bit < 8) set(8, bit + 1, isDark);
    else if (bit === 8) set(7, 8, isDark);
    else set(14 - bit, 8, isDark);
    if (bit < 8) set(width - 1 - bit, 8, isDark);
    else set(8, width - 15 + bit, isDark);
  }
  set(8, width - 8, true);
  if (version > 6) {
    let rest = version;
    for (let n = 0; n < 12; n++) rest = (rest << 1) ^ ((rest >> 11) * 0x1f25);
    const value = (version << 12) | rest;
    for (let bit = 0; bit < 18; bit++) {
      const near = Math.floor(bit / 3);
      const far = width - 11 + (bit % 3);
      set(far, near, bitOf(value, bit));
      set(near, far, bitOf(value, bit));
    }
  }

  // Two columns at a time from the right, up and down, around what is there.
  const stream = codewords(bytes, version);
  let at = 0;
  for (let right = width - 1; right > 0; right -= 2) {
    if (right === 6) right = 5;
    const goesUp = ((right + 1) & 2) === 0;
    for (let step = 0; step < width; step++)
      for (const x of [right, right - 1]) {
        const y = goesUp ? width - 1 - step : step;
        if (rows[y][x] !== undefined) continue;
        const isDark = at < stream.length * 8 && bitOf(stream[at >> 3], 7 - (at & 7));
        at += 1;
        rows[y][x] = isDark !== ((x + y) % 2 === 0);
      }
  }
  return rows.map((row) => row.map((isDark) => !!isDark));
}
