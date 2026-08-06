/**
 * Parse markdown/abstract.md → web paragraphs + LaTeX abstract.tex body.
 */
import { existsSync, readFileSync } from 'node:fs';

/**
 * @param {string} raw
 * @returns {{ paragraphs: string[], tex: string }}
 */
export function parseAbstractMarkdown(raw) {
  const paragraphs = [];
  let current = [];

  for (const line of raw.split(/\r?\n/)) {
    const trimmed = line.trim();
    if (!trimmed || trimmed.startsWith('%')) {
      if (current.length) {
        paragraphs.push(current.join(' '));
        current = [];
      }
      continue;
    }
    current.push(trimmed);
  }
  if (current.length) paragraphs.push(current.join(' '));

  const tex = paragraphs.length ? `${paragraphs.join('\n\n')}\n` : '';
  return { paragraphs, tex };
}

/**
 * @param {string} path
 * @returns {{ paragraphs: string[], tex: string }}
 */
export function readAbstractFromFile(path) {
  if (!existsSync(path)) return { paragraphs: [], tex: '' };
  return parseAbstractMarkdown(readFileSync(path, 'utf8'));
}
