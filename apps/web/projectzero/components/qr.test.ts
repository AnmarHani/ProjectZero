// SPDX-License-Identifier: AGPL-3.0-only

import assert from "node:assert/strict";
import { test } from "node:test";
import { qrCode } from "./qr";

/** Compared once with what another program draws. */
const EXPECTED = [
  "#######...#.#.#######",
  "#.....#.....#.#.....#",
  "#.###.#.#.#...#.###.#",
  "#.###.#.....#.#.###.#",
  "#.###.#..#.##.#.###.#",
  "#.....#..###..#.....#",
  "#######.#.#.#.#######",
  "........#.#..........",
  "###.#####.#.###...#..",
  ".#...#..#..#.#.#...##",
  "##..###.#.##.###.####",
  ".#.###.#######.##..##",
  "##.#.##....#.###.#...",
  "........#.....#..#..#",
  "#######.#.#.#...#..##",
  "#.....#.###...#....#.",
  "#.###.#.##..#.#.#..##",
  "#.###.#..###.#.#..##.",
  "#.###.#.#..#.###.#..#",
  "#.....#.#.####.###.#.",
  "#######.####.###..###",
];

test("the smallest code is the one every reader knows", () => {
  const drawn = qrCode("zero")!.map((row) => row.map((isDark) => (isDark ? "#" : ".")).join(""));
  assert.deepEqual(drawn, EXPECTED);
});

test("a longer text gets a larger code, until it is too long", () => {
  const widthOf = (length: number) => qrCode("a".repeat(length))?.length;
  assert.deepEqual([17, 18, 134, 135, 858, 859].map(widthOf), [21, 25, 41, 45, 97, undefined]);
});
