/**
 * Font paths and family names for resvg / rsvg-convert figure rasterization.
 */
import { execSync } from 'node:child_process';
import { existsSync } from 'node:fs';
import { homedir } from 'node:os';
import { join } from 'node:path';
import { detectCJKFont } from './detect-cjk-font.mjs';

const SANS_CANDIDATES = [
  'Source Sans 3',
  'Source Sans Pro',
  'TeX Gyre Heros',
  'DejaVu Sans',
  'Liberation Sans',
  'Noto Sans',
  'Arial',
];

const MONO_CANDIDATES = [
  'TeX Gyre Cursor',
  'Libertinus Mono',
  'DejaVu Sans Mono',
  'Liberation Mono',
  'Noto Sans Mono',
];

/**
 * @param {string[]} candidates
 * @returns {string|undefined}
 */
function pickInstalledFamily(candidates) {
  let families;
  try {
    const out = execSync('fc-list : family', {
      encoding: 'utf8',
      stdio: ['pipe', 'pipe', 'ignore'],
    });
    families = new Set(
      out
        .split('\n')
        .map((line) => line.split(',')[0]?.trim())
        .filter(Boolean),
    );
  } catch {
    return candidates[0];
  }

  for (const name of candidates) {
    if (families.has(name)) return name;
    for (const f of families) {
      if (f.includes(name) || name.includes(f)) return f;
    }
  }
  return candidates[0];
}

/**
 * @returns {string[]}
 */
function defaultFontDirs() {
  const dirs = [
    '/usr/share/fonts',
    '/usr/local/share/fonts',
    join(homedir(), '.local/share/fonts'),
    join(homedir(), '.fonts'),
  ];
  return dirs.filter((d) => existsSync(d));
}

/**
 * Families and dirs passed to resvg / rsvg-convert.
 * @returns {{
 *   sans: string;
 *   mono: string;
 *   cjk: string;
 *   resvgFont: import('@resvg/resvg-js').ResvgRenderOptions['font'];
 * }}
 */
export function getFigureFontConfig() {
  const sans = pickInstalledFamily(SANS_CANDIDATES) ?? 'DejaVu Sans';
  const mono = pickInstalledFamily(MONO_CANDIDATES) ?? 'DejaVu Sans Mono';
  const cjk = detectCJKFont();
  const fontDirs = defaultFontDirs();

  return {
    sans,
    mono,
    cjk,
    resvgFont: {
      loadSystemFonts: true,
      fontDirs,
      defaultFontFamily: sans,
      sansSerifFamily: sans,
      serifFamily: sans,
      monospaceFamily: mono,
    },
  };
}

/** Layout width in SVG user units (matches web column). */
export const FIGURE_LAYOUT_WIDTH = 820;

/** Raster export width in pixels (~3× for print at \\linewidth). */
export const FIGURE_RASTER_WIDTH = 2460;
