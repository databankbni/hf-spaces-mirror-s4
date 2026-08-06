/**
 * Detect a CJK font available on the system for XeLaTeX.
 */
import { execSync } from 'node:child_process';

const FALLBACKS = [
  'Noto Serif CJK SC',
  'Noto Sans CJK SC',
  'Source Han Serif SC',
  'Source Han Sans SC',
  'AR PL UMing CN',
  'SimSun',
  'Microsoft YaHei',
];

/**
 * @returns {string}
 */
export function detectCJKFont() {
  if (process.env.CJK_FONT) return process.env.CJK_FONT;

  try {
    const out = execSync('fc-list :lang=zh family', { encoding: 'utf8', stdio: ['pipe', 'pipe', 'ignore'] });
    const families = new Set();
    for (const line of out.split('\n')) {
      const m = line.match(/^([^,]+)/);
      if (m) families.add(m[1].trim());
    }
    for (const name of FALLBACKS) {
      if (families.has(name)) return name;
      for (const f of families) {
        if (f.includes(name) || name.includes(f)) return f;
      }
    }
    const first = [...families][0];
    if (first) return first;
  } catch {
    /* fc-list unavailable */
  }

  return FALLBACKS[0];
}
