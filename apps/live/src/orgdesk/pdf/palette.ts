// SPDX-License-Identifier: AGPL-3.0-only

/** Colours for the series and slices of a chart, starting with the brand colour and turning around the colour wheel. */
export function palette(brand: string, count: number): string[] {
  const [hue, saturation, lightness] = toHsl(brand);
  const usable = Math.min(Math.max(saturation, 0.45), 0.85);
  const base = Math.min(Math.max(lightness, 0.35), 0.55);
  return Array.from({ length: count }, (_, index) => {
    const turned = (hue + index * 137.508) % 360;
    const shade = base + (index % 2 === 0 ? 0 : 0.12);
    return index === 0 ? brand : toHex(turned, usable, Math.min(shade, 0.7));
  });
}

/** A light shade of the colour, for tracks and the background of a header. */
export function tint(color: string, amount = 0.88): string {
  const [hue, saturation, lightness] = toHsl(color);
  return toHex(hue, saturation, lightness + (1 - lightness) * amount);
}

function toHsl(hex: string): [number, number, number] {
  const [red, green, blue] = [1, 3, 5].map((at) => parseInt(hex.slice(at, at + 2), 16) / 255);
  const high = Math.max(red, green, blue);
  const low = Math.min(red, green, blue);
  const lightness = (high + low) / 2;
  if (high === low) return [0, 0, lightness];
  const span = high - low;
  const saturation = lightness > 0.5 ? span / (2 - high - low) : span / (high + low);
  const hue =
    high === red
      ? (green - blue) / span + (green < blue ? 6 : 0)
      : high === green
        ? (blue - red) / span + 2
        : (red - green) / span + 4;
  return [hue * 60, saturation, lightness];
}

function toHex(hue: number, saturation: number, lightness: number): string {
  const chroma = (1 - Math.abs(2 * lightness - 1)) * saturation;
  const part = chroma * (1 - Math.abs(((hue / 60) % 2) - 1));
  const offset = lightness - chroma / 2;
  const [red, green, blue] =
    hue < 60
      ? [chroma, part, 0]
      : hue < 120
        ? [part, chroma, 0]
        : hue < 180
          ? [0, chroma, part]
          : hue < 240
            ? [0, part, chroma]
            : hue < 300
              ? [part, 0, chroma]
              : [chroma, 0, part];
  return `#${[red, green, blue]
    .map((channel) =>
      Math.round((channel + offset) * 255)
        .toString(16)
        .padStart(2, "0")
    )
    .join("")}`;
}
