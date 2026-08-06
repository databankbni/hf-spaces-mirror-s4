/**
 * Transform source markdown into MDX-compatible chapter content.
 */

/**
 * Remove document title (first H1), [TOC], HTML comments.
 * @param {string} content
 */
export function stripDocumentPreamble(content) {
  let out = content;
  // Remove first H1 title line
  out = out.replace(/^#\s+.+\n+/, '');
  out = out.replace(/^\[TOC\]\s*\n+/i, '');
  out = out.replace(/<!--[\s\S]*?-->\s*\n/g, '');
  return out.trimStart();
}

/**
 * Strip Pandoc-style {#id} from headings.
 * @param {string} content
 */
export function stripHeadingIds(content) {
  return content.replace(/^(#{1,6}\s+[^{#\n]+)\{[^}]+\}\s*$/gm, '$1');
}

/**
 * Shift all heading levels down by one (H1→H2, etc.)
 * @param {string} content
 */
export function shiftHeadingLevels(content) {
  let out = content;
  out = out.replace(/^##### (.*)$/gim, '###### $1');
  out = out.replace(/^#### (.*)$/gim, '##### $1');
  out = out.replace(/^### (.*)$/gim, '#### $1');
  out = out.replace(/^## (.*)$/gim, '### $1');
  out = out.replace(/^# (.*)$/gim, '## $1');
  return out;
}

/**
 * Under Part III, promote ### numbered sections to ##
 * @param {string} content
 */
export function normalizePartThreeHeadings(content) {
  const partThreeRe = /^## III\.[\s\S]*?(?=^## Conclusion|\Z)/m;
  const m = content.match(partThreeRe);
  if (!m) return content;
  let fixed = m[0];
  // After shiftHeadingLevels, Part III subsections are #### N.
  fixed = fixed.replace(/^#{3,4} (\d+\.)/gm, '## $1');
  return content.replace(partThreeRe, fixed);
}

export function ensureCitationSpacing(content) {
  return content.replace(/([^\s\[(])\[@/g, '$1 [@');
}

/**
 * Escape $ before digits so MDX/remark-math does not treat currency as inline math.
 * @param {string} content
 */
export function escapeCurrencyDollars(content) {
  return content.replace(/(?<!\\)\$(?=\d)/g, '\\$');
}

/**
 * Apply all MDX prep transforms (one-time migration from raw markdown).
 * @param {string} content
 */
export function prepareMarkdownForMdx(content) {
  let out = stripDocumentPreamble(content);
  out = stripHeadingIds(out);
  out = shiftHeadingLevels(out);
  out = normalizePartThreeHeadings(out);
  return out.trim() + '\n';
}

/**
 * Apply all MDX prep transforms for generated chapter output.
 * @param {string} content
 */
export function prepareMarkdownForMdxOutput(content) {
  return ensureCitationSpacing(escapeCurrencyDollars(content.trim())) + '\n';
}

/**
 * Split prepared markdown into named chapters.
 * @param {string} content - Body only (no footnotes)
 * @returns {Record<string, string>}
 */
export function splitIntoChapters(content) {
  const sections = {
    introduction: '',
    'part-i': '',
    'part-ii': '',
    'part-iii': '',
    conclusion: '',
  };

  const introMatch = content.match(/^## Introduction\b([\s\S]*?)(?=^## I\.)/m);
  if (introMatch) sections.introduction = `## Introduction${introMatch[1]}`.trim();

  const partIMatch = content.match(/^## I\.[\s\S]*?(?=^## II\.)/m);
  if (partIMatch) sections['part-i'] = partIMatch[0].trim();

  const partIIMatch = content.match(/^## II\.[\s\S]*?(?=^## III\.)/m);
  if (partIIMatch) sections['part-ii'] = partIIMatch[0].trim();

  const partIIIMatch = content.match(/^## III\.[\s\S]*?(?=^## Conclusion)/m);
  if (partIIIMatch) sections['part-iii'] = partIIIMatch[0].trim();

  const conclusionMatch = content.match(/^## Conclusion\b([\s\S]*)/m);
  if (conclusionMatch) sections.conclusion = `## Conclusion${conclusionMatch[1]}`.trim();

  return sections;
}
