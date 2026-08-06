/**
 * Generate comparison card figure SVGs from comparison-cards.json.
 */
import { wrapText } from './latex-utils.mjs';
import { FIGURE_LAYOUT_WIDTH } from './detect-figure-fonts.mjs';

const COLORS = {
  border: '#d0d5dc',
  surface: '#ffffff',
  headerBg: '#f3f5f8',
  accent: '#5a6b7d',
  text: '#1a1a1a',
  muted: '#4a4a4a',
  us: '#4a6fa5',
  usBg: '#f4f7fb',
  usBorder: '#c5d4e8',
  cn: '#c47a2a',
  cnBg: '#fdf8f3',
  cnBorder: '#e8d4bc',
};

const FONTS = {
  sans: 'Source Sans 3, Source Sans Pro, TeX Gyre Heros, DejaVu Sans, sans-serif',
  mono: 'TeX Gyre Cursor, DejaVu Sans Mono, Liberation Mono, monospace',
};

const TYPE = {
  cardEyebrow: 13,
  cardThesis: 12,
  cardSide: 10.5,
  bandLabel: 12,
  pointHead: 12.5,
  pointGloss: 11.5,
};

const LAYOUT = {
  cellPadX: 12,
  cellPadY: 11,
  headLineHeight: 17,
  glossLineHeight: 15,
  headGlossGap: 5,
  minRowContent: 22,
  headCharsPerPx: 6.2,
  glossCharsPerPx: 5.2,
  maxGlossLines: 3,
};

const WIDTH = FIGURE_LAYOUT_WIDTH;
const PAD = 14;
const COL_W = 388;
const COL_GAP = 16;
const US_X = PAD;
const CN_X = PAD + COL_W + COL_GAP;
const COL_INNER_W = COL_W - LAYOUT.cellPadX * 2;

/**
 * @param {object} data
 * @returns {Map<string, string>}
 */
export function buildComparisonSvgFiles(data) {
  const files = new Map();
  for (const card of data.cards) {
    files.set(`${card.id}.svg`, renderCard(card));
  }
  return files;
}

/**
 * @param {object} card
 */
function renderCard(card) {
  const headerH = 114;
  let y = headerH + 22;
  const bandHeights = card.bands.map((band) => estimateBandHeight(band));
  const contentH = bandHeights.reduce((a, b) => a + b, 0);
  const h = headerH + contentH + PAD;

  let svg = svgOpen(WIDTH, h);
  svg += `<defs><linearGradient id="sideGrad" x1="0%" y1="0%" x2="100%" y2="0%"><stop offset="0%" stop-color="${COLORS.us}"/><stop offset="50%" stop-color="#8a7a6a"/><stop offset="100%" stop-color="${COLORS.cn}"/></linearGradient></defs>`;
  svg += rect(0, 0, WIDTH, h, COLORS.surface, COLORS.border, 12);
  svg += rect(0, 0, 3, headerH, COLORS.accent);
  svg += rect(0, 0, WIDTH, headerH, COLORS.headerBg);
  svg += `<line x1="0" y1="${headerH}" x2="${WIDTH}" y2="${headerH}" stroke="${COLORS.border}"/>`;
  svg += textEl(PAD, 30, card.eyebrow, TYPE.cardEyebrow, 700, COLORS.accent, {
    family: FONTS.mono,
    letterSpacing: 0.02,
  });

  const thesisLines = wrapText(card.thesis, 88);
  thesisLines.slice(0, 2).forEach((line, i) => {
    svg += textEl(PAD, 50 + i * 16, line, TYPE.cardThesis, 400, COLORS.muted, { family: FONTS.sans });
  });

  svg += textEl(PAD, 82, '● UNITED STATES', TYPE.cardSide, 700, COLORS.us, {
    letterSpacing: 0.07,
    family: FONTS.sans,
  });
  svg += `<rect x="132" y="76" width="556" height="3" rx="1.5" fill="url(#sideGrad)" opacity="0.75"/>`;
  svg += textEl(WIDTH - PAD, 82, 'CHINA ●', TYPE.cardSide, 700, COLORS.cn, {
    letterSpacing: 0.07,
    anchor: 'end',
    family: FONTS.sans,
  });

  card.bands.forEach((band) => {
    svg += textEl(PAD, y, band.label, TYPE.bandLabel, 700, COLORS.text, { family: FONTS.sans });
    y += 18;

    const maxRows = Math.max(band.us.length, band.cn.length);
    const rowHeights = [];
    for (let r = 0; r < maxRows; r += 1) {
      const usBlock = measurePointBlock(band.us[r], COL_INNER_W);
      const cnBlock = measurePointBlock(band.cn[r], COL_INNER_W);
      rowHeights.push(
        Math.max(usBlock, cnBlock, LAYOUT.minRowContent) + LAYOUT.cellPadY * 2,
      );
    }
    const gridH = rowHeights.reduce((sum, rh) => sum + rh, 0);

    svg += rect(US_X, y, COL_W, gridH, COLORS.usBg, COLORS.usBorder, 8);
    svg += rect(CN_X, y, COL_W, gridH, COLORS.cnBg, COLORS.cnBorder, 8);

    let rowTop = y;
    for (let r = 0; r < maxRows; r += 1) {
      const rowH = rowHeights[r];
      if (band.us[r]) {
        svg += renderPointInRow(US_X + LAYOUT.cellPadX, rowTop, rowH, band.us[r], COL_INNER_W);
      }
      if (band.cn[r]) {
        svg += renderPointInRow(CN_X + LAYOUT.cellPadX, rowTop, rowH, band.cn[r], COL_INNER_W);
      }
      rowTop += rowH;
    }

    y += gridH + 20;
  });

  svg += svgClose();
  return svg;
}

/**
 * @param {object} band
 */
function estimateBandHeight(band) {
  const maxRows = Math.max(band.us.length, band.cn.length);
  let gridH = 0;
  for (let r = 0; r < maxRows; r += 1) {
    const usBlock = measurePointBlock(band.us[r], COL_INNER_W);
    const cnBlock = measurePointBlock(band.cn[r], COL_INNER_W);
    gridH += Math.max(usBlock, cnBlock, LAYOUT.minRowContent) + LAYOUT.cellPadY * 2;
  }
  return 18 + gridH + 20;
}

/**
 * @param {{ head?: string, gloss?: string }|null|undefined} point
 * @param {number} maxW
 */
function measurePointBlock(point, maxW) {
  if (!point) return 0;
  const headLines = wrapText(point.head, Math.floor(maxW / LAYOUT.headCharsPerPx));
  const glossLines = wrapText(point.gloss, Math.floor(maxW / LAYOUT.glossCharsPerPx)).slice(
    0,
    LAYOUT.maxGlossLines,
  );
  const headH = LAYOUT.headLineHeight;
  const glossH = glossLines.length
    ? LAYOUT.headGlossGap + glossLines.length * LAYOUT.glossLineHeight
    : 0;
  return headH + glossH;
}

/**
 * @param {number} x
 * @param {number} rowTop
 * @param {number} rowH
 * @param {{ head: string, gloss: string }} point
 * @param {number} maxW
 */
function renderPointInRow(x, rowTop, rowH, point, maxW) {
  const contentH = measurePointBlock(point, maxW);
  const offsetY = Math.max(LAYOUT.cellPadY, (rowH - contentH) / 2);
  const headLines = wrapText(point.head, Math.floor(maxW / LAYOUT.headCharsPerPx));
  const glossLines = wrapText(point.gloss, Math.floor(maxW / LAYOUT.glossCharsPerPx)).slice(
    0,
    LAYOUT.maxGlossLines,
  );

  let s = '';
  const baseY = rowTop + offsetY;
  const headBaseline = baseY + TYPE.pointHead * 0.88;
  s += textEl(x, headBaseline, headLines[0] ?? '', TYPE.pointHead, 700, COLORS.text, {
    family: FONTS.sans,
    lang: point.head,
  });

  glossLines.forEach((line, i) => {
    const glossY =
      baseY +
      LAYOUT.headLineHeight +
      LAYOUT.headGlossGap +
      i * LAYOUT.glossLineHeight +
      TYPE.pointGloss * 0.88;
    s += textEl(x, glossY, line, TYPE.pointGloss, 400, COLORS.muted, {
      family: FONTS.sans,
      lang: line,
    });
  });

  return s;
}

function svgOpen(w, h) {
  return `<svg xmlns="http://www.w3.org/2000/svg" width="${w}" height="${h}" viewBox="0 0 ${w} ${h}">\n`;
}

function svgClose() {
  return '</svg>\n';
}

function rect(x, y, w, h, fill, stroke, rx = 0) {
  const ry = rx ? ` rx="${rx}" ry="${rx}"` : '';
  const s = stroke ? ` stroke="${stroke}"` : '';
  return `<rect x="${x}" y="${y}" width="${w}" height="${h}" fill="${fill}"${s}${ry}/>\n`;
}

/**
 * @param {number} x
 * @param {number} y
 * @param {string} text
 * @param {number} size
 * @param {number} weight
 * @param {string} fill
 * @param {{ letterSpacing?: number; anchor?: string; family?: string; lang?: string }} [opts]
 */
function textEl(x, y, text, size, weight, fill, opts = {}) {
  const safe = escapeXml(text);
  const ls = opts.letterSpacing ? ` letter-spacing="${opts.letterSpacing}em"` : '';
  const anchorAttr = opts.anchor && opts.anchor !== 'start' ? ` text-anchor="${opts.anchor}"` : '';
  const family = opts.family ?? FONTS.sans;
  const langAttr = opts.lang && /[\u4e00-\u9fff]/.test(opts.lang) ? ' xml:lang="zh"' : '';
  return `<text x="${x}" y="${y}" font-family="${family}" font-size="${size}" font-weight="${weight}" fill="${fill}"${ls}${anchorAttr}${langAttr}>${safe}</text>\n`;
}

function escapeXml(s) {
  return String(s)
    .replace(/&/g, '&amp;')
    .replace(/</g, '&lt;')
    .replace(/>/g, '&gt;')
    .replace(/"/g, '&quot;');
}
