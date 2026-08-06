/**
 * Post-process Pandoc LaTeX output: figure paths, citation sanity checks.
 */
import { existsSync } from 'node:fs';
import { join, dirname } from 'node:path';
import { fileURLToPath } from 'node:url';

const BUILD_FIGURES = join(dirname(fileURLToPath(import.meta.url)), '../../../latex/build/figures');

/**
 * @param {string} name
 */
function figureInclude(name) {
  const pdf = join(BUILD_FIGURES, `${name}.pdf`);
  const png = join(BUILD_FIGURES, `${name}.png`);
  const ext = existsSync(pdf) ? 'pdf' : 'png';
  if (!existsSync(pdf) && !existsSync(png)) {
    console.warn(`Warning: missing figure ${name}.pdf / ${name}.png`);
  }
  return `\\includegraphics[width=\\linewidth,keepaspectratio]{figures/${name}.${ext}}`;
}

/**
 * Prefer vector PDF figures; fall back to high-res PNG when PDF is missing.
 * @param {string} tex
 */
function normalizeFigures(tex) {
  return tex.replace(
    /\\includegraphics(\[[^\]]*\])?\{figures\/([^}]+)\.(pdf|png|svg)\}/g,
    (match, opts, name) => {
      const inc = figureInclude(name);
      if (!opts) return inc;
      const optInner = opts.slice(1, -1);
      const merged = optInner.includes('keepaspectratio')
        ? optInner
        : `${optInner},keepaspectratio`;
      return inc.replace('[width=\\linewidth,keepaspectratio]', `[${merged}]`);
    },
  );
}

/**
 * @param {string} rawTex
 * @returns {string}
 */
export function postprocessBodyTex(rawTex) {
  let tex = normalizeFigures(rawTex);

  const rawCites = tex.match(/\[@\w+/g);
  if (rawCites?.length) {
    console.warn(
      `Warning: ${rawCites.length} unresolved [@citekey] in body.tex (expected \\\\cite{key} from body.md).`,
    );
  }

  const escapedCites = tex.match(/\{\[\}@[^}]+\{\]\}/g);
  if (escapedCites?.length) {
    console.warn(
      `Warning: ${escapedCites.length} escaped Pandoc cite tokens — run replacePandocCitations before Pandoc.`,
    );
  }

  return tex;
}
