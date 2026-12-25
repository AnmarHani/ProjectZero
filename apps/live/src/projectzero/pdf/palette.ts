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

/** A light shade of the colour, for tracks and the background of a header: so much white in it, so it stays calm. */
export function tint(color: string, amount = 0.88): string {
  const parts = [1, 3, 5].map((at) => {
    const part = parseInt(color.slice(at, at + 2), 16);
    return Math.round(part + (255 - part) * amount)
      .toString(16)
      .padStart(2, "0");
  });
  return `#${parts.join("")}`.toUpperCase();
}

/** White or ink, whichever is easier to read on the colour. */
export function onColor(color: string): "#FFFFFF" | "#1F2328" {
  const [red, green, blue] = [1, 3, 5].map((at) => {
    const share = parseInt(color.slice(at, at + 2), 16) / 255;
    return share <= 0.03928 ? share / 12.92 : ((share + 0.055) / 1.055) ** 2.4;
  });
  const light = 0.2126 * red + 0.7152 * green + 0.0722 * blue;
  return 1.05 / (light + 0.05) >= 4.5 ? "#FFFFFF" : "#1F2328";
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
