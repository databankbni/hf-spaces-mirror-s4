/**
 * LaTeX escaping and small text utilities.
 */

const LATEX_SPECIAL = /[&%$#_{}~^\\]/g;

/** @param {string} text */
export function escapeLatex(text) {
  if (!text) return '';
  return String(text)
    .replace(/\\/g, '\\textbackslash{}')
    .replace(LATEX_SPECIAL, (ch) => {
      if (ch === '&') return '\\&';
      if (ch === '%') return '\\%';
      if (ch === '$') return '\\$';
      if (ch === '#') return '\\#';
      if (ch === '_') return '\\_';
      if (ch === '{') return '\\{';
      if (ch === '}') return '\\}';
      if (ch === '~') return '\\textasciitilde{}';
      if (ch === '^') return '\\textasciicircum{}';
      return ch;
    });
}

/** Strip HTML tags and decode common entities for plain text. */
export function stripHtml(html) {
  return String(html || '')
    .replace(/<br\s*\/?>/gi, '\n')
    .replace(/<\/p>\s*<p>/gi, '\n\n')
    .replace(/<[^>]+>/g, '')
    .replace(/&amp;/g, '&')
    .replace(/&lt;/g, '<')
    .replace(/&gt;/g, '>')
    .replace(/&quot;/g, '"')
    .replace(/&#39;/g, "'")
    .trim();
}

/** Wrap text into lines of at most maxLen characters (word-aware). */
export function wrapText(text, maxLen) {
  const words = String(text).split(/\s+/);
  const lines = [];
  let line = '';
  for (const word of words) {
    const next = line ? `${line} ${word}` : word;
    if (next.length > maxLen && line) {
      lines.push(line);
      line = word;
    } else {
      line = next;
    }
  }
  if (line) lines.push(line);
  return lines;
}
