/**
 * Parse GFM footnotes and convert to BibTeX entries.
 */

const URL_RE = /\[([^\]]*)\]\((https?:\/\/[^)]+)\)/g;
const BARE_URL_RE = /https?:\/\/[^\s<>"')\]]+/g;
const YEAR_RE = /\b(19|20)\d{2}\b/g;
const PROMULGATED_RE = /promulgated by ([^,(]+)/i;
const PUBLISHED_BY_RE = /published by ([^,(]+)/i;
const ARTICLE_SOURCES = /reuters|bloomberg|cnbc|scmp|south china morning post|forbes|the information|chinadaily|yahoo finance/i;

/**
 * @param {string} content - Full markdown with footnotes
 * @returns {{ body: string, footnotes: Map<string, string> }}
 */
export function splitBodyAndFootnotes(content) {
  const markers = [
    /<!--\s*Footnotes[^>]*-->\s*\n## Notes\s*\n/i,
    /\n## Notes\s*\n/,
  ];
  for (const re of markers) {
    const m = content.match(re);
    if (m) {
      const idx = content.search(re);
      return {
        body: content.slice(0, idx).trimEnd(),
        footnotes: parseFootnoteBlock(content.slice(idx + m[0].length)),
      };
    }
  }
  return { body: content, footnotes: new Map() };
}

/**
 * @param {string} block
 * @returns {Map<string, string>}
 */
export function parseFootnoteBlock(block) {
  const footnotes = new Map();
  const parts = block.split(/\n(?=\[\^\d+\]:)/);
  for (const part of parts) {
    const m = part.match(/^\[\^(\d+)\]:\s*\n?([\s\S]*)/);
    if (m) footnotes.set(m[1], m[2].trim());
  }
  return footnotes;
}

/**
 * @param {string} text
 * @returns {string[]}
 */
export function extractUrls(text) {
  const urls = [];
  let m;
  URL_RE.lastIndex = 0;
  while ((m = URL_RE.exec(text)) !== null) urls.push(m[2]);
  if (urls.length === 0) {
    BARE_URL_RE.lastIndex = 0;
    while ((m = BARE_URL_RE.exec(text)) !== null) urls.push(m[0].replace(/[.,;:]+$/, ''));
  }
  return [...new Set(urls)];
}

/**
 * @param {string} text
 * @returns {string|null}
 */
export function extractTitle(text) {
  const italic = text.match(/\*([^*]+)\*/);
  if (italic) return cleanTitle(italic[1]);
  const link = text.match(/^\[([^\]]+)\]/);
  if (link) return cleanTitle(link[1]);
  const beforeParen = text.split('(')[0].trim();
  if (beforeParen.length > 10) return cleanTitle(beforeParen.slice(0, 200));
  return cleanTitle(text.slice(0, 120));
}

function cleanTitle(s) {
  return s
    .replace(/\*+/g, '')
    .replace(/\s+/g, ' ')
    .replace(/^[\s,.]+|[\s,.]+$/g, '')
    .trim();
}

/**
 * @param {string} text
 * @returns {string|null}
 */
export function extractYear(text) {
  const prom = text.match(/(?:promulgated|published|effective)[^0-9]{0,30}((?:Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec)\.?\s+\d{1,2},?\s+)?(\d{4})/i);
  if (prom) return prom[2];
  const years = [...text.matchAll(YEAR_RE)].map((x) => x[0]);
  return years.length ? years[years.length - 1] : null;
}

/**
 * @param {string} text
 * @returns {string}
 */
export function extractAuthor(text) {
  const prom = text.match(PROMULGATED_RE);
  if (prom) return wrapAuthor(prom[1].trim());
  const pub = text.match(PUBLISHED_BY_RE);
  if (pub) return wrapAuthor(pub[1].trim());
  if (/white house|executive order|u\.s\.|u\.s,|ftc|nsf|doj|department of justice|gao|nist|sec\.gov/i.test(text)) {
    if (/ftc/i.test(text)) return '{Federal Trade Commission}';
    if (/nsf/i.test(text)) return '{National Science Foundation}';
    if (/white house|executive order/i.test(text)) return '{White House}';
    if (/department of justice|doj/i.test(text)) return '{U.S. Department of Justice}';
    if (/gao/i.test(text)) return '{U.S. Government Accountability Office}';
    if (/nist/i.test(text)) return '{NIST}';
    if (/european commission/i.test(text)) return '{European Commission}';
    return '{U.S. Government}';
  }
  if (/state council|national people|cyberspace admin|ministry of|supreme people|samr|nda\.gov|cac\.gov|gov\.cn/i.test(text)) {
    if (/state council/i.test(text)) return '{State Council of China}';
    if (/cyberspace admin|cac\.gov/i.test(text)) return '{Cyberspace Administration of China}';
    if (/national people|npc\.gov/i.test(text)) return '{National People\'s Congress of China}';
    if (/supreme people/i.test(text)) return '{Supreme People\'s Court of China}';
    return '{Government of China}';
  }
  if (/reuters/i.test(text)) return '{Reuters}';
  if (/bloomberg/i.test(text)) return '{Bloomberg}';
  if (/cnbc/i.test(text)) return '{CNBC}';
  if (/council on foreign relations|cfr\.org/i.test(text)) return '{Council on Foreign Relations}';
  if (/reddit/i.test(text)) return '{Reddit, Inc.}';
  if (/meta/i.test(text)) return '{Meta}';
  if (/intel/i.test(text)) return '{Intel}';
  if (/weride/i.test(text)) return '{WeRide}';
  if (/z\.ai|zhipu/i.test(text)) return '{Zhipu AI}';
  if (/digichina/i.test(text)) return '{DigiChina}';
  if (/lexology/i.test(text)) return '{Lexology}';
  if (/skadden/i.test(text)) return '{Skadden, Arps, Slate, Meagher & Flom LLP}';
  if (/uscc/i.test(text)) return '{U.S.-China Economic and Security Review Commission}';
  return '{Unknown}';
}

function wrapAuthor(name) {
  name = name.replace(/\*+/g, '').trim();
  if (!name) return '{Unknown}';
  if (/^(the|a|an)\s/i.test(name)) return `{${name}}`;
  return `{${name}}`;
}

/**
 * @param {string} title
 * @param {string} author
 * @param {string|null} year
 * @param {number} id
 * @returns {string}
 */
export function generateCiteKey(title, author, year, id) {
  const authorPart = author
    .replace(/[{}]/g, '')
    .split(/\s+/)
    .filter(Boolean)
    .map((w) => w.replace(/[^a-zA-Z0-9]/g, ''))
    .filter((w) => w.length > 2)
    .slice(0, 2)
    .join('')
    .toLowerCase() || 'ref';

  const titleWords = title
    .replace(/[^a-zA-Z0-9\s]/g, ' ')
    .split(/\s+/)
    .filter((w) => w.length > 3 && !/^(the|and|for|with|from|that|this|into|over|under)$/i.test(w))
    .slice(0, 2)
    .map((w) => w.charAt(0).toUpperCase() + w.slice(1).toLowerCase())
    .join('');

  const y = year || 'nd';
  let key = `${authorPart}${titleWords}${y}`.replace(/[^a-zA-Z0-9]/g, '');
  if (!key || key.length < 4) key = `ref${id}${y}`;
  return key.charAt(0).toLowerCase() + key.slice(1);
}

/**
 * @param {string} text
 * @returns {'article'|'misc'}
 */
export function inferEntryType(text) {
  if (ARTICLE_SOURCES.test(text) && /published by/i.test(text)) return 'article';
  if (ARTICLE_SOURCES.test(text) && !/promulgated by/i.test(text)) return 'misc';
  return 'misc';
}

/**
 * Escape BibTeX special chars in values
 * @param {string} s
 */
export function bibEscape(s) {
  return String(s || '')
    .replace(/\\/g, '\\\\')
    .replace(/[{}]/g, '')
    .replace(/\s+/g, ' ')
    .trim();
}

/**
 * @param {string} id
 * @param {string} text
 * @returns {{ key: string, entry: string, url: string|null, dedupKey: string }}
 */
export function footnoteToBibEntry(id, text) {
  const urls = extractUrls(text);
  const url = urls[0] || null;
  const title = extractTitle(text) || `Reference ${id}`;
  const year = extractYear(text);
  const author = extractAuthor(text);
  const type = inferEntryType(text);
  const key = generateCiteKey(title, author, year, Number(id));

  const chineseMatch = text.match(/[\u4e00-\u9fff][\u4e00-\u9fff\s《》「」【】（）()\-—\d]+/);
  const noteParts = [];
  if (chineseMatch) noteParts.push(chineseMatch[0].trim());
  const plainNote = text.replace(/\*+/g, '').replace(URL_RE, '$1').trim();
  if (plainNote.length < 500) noteParts.push(plainNote);

  const fields = [];
  fields.push(`  title  = {${bibEscape(title)}}`);
  fields.push(`  author = {${author}}`);
  if (year) fields.push(`  year   = {${year}}`);
  else fields.push(`  year   = {n.d.}`);
  if (url) fields.push(`  url    = {${url}}`);
  if (type === 'article') fields.push(`  journal = {News article}`);
  if (noteParts.length) fields.push(`  note   = {${bibEscape(noteParts.join(' | ').slice(0, 800))}}`);

  const dedupKey = url || normalizeTitle(title);

  return {
    key,
    entry: `@${type}{${key},\n${fields.join(',\n')}\n}`,
    url,
    dedupKey,
  };
}

function normalizeTitle(t) {
  return t.toLowerCase().replace(/[^a-z0-9]+/g, '').slice(0, 80);
}

/**
 * Build bibliography from footnotes with deduplication.
 * @param {Map<string, string>} footnotes
 * @returns {{ bib: string, citationMap: Record<string, string>, entries: Map<string, string> }}
 */
export function buildBibliography(footnotes) {
  const citationMap = {};
  const dedupIndex = new Map(); // dedupKey -> cite key
  const entries = new Map(); // cite key -> bib entry string
  const usedKeys = new Set();

  const sortedIds = [...footnotes.keys()].sort((a, b) => Number(a) - Number(b));

  for (const id of sortedIds) {
    const text = footnotes.get(id);
    let { key, entry, dedupKey } = footnoteToBibEntry(id, text);

    if (dedupIndex.has(dedupKey)) {
      citationMap[id] = dedupIndex.get(dedupKey);
      continue;
    }

    // Ensure unique keys
    let finalKey = key;
    let n = 2;
    while (usedKeys.has(finalKey)) {
      finalKey = `${key}${n}`;
      n++;
    }
    key = finalKey;
    entry = entry.replace(/^@\w+\{[^,]+/, `@${inferEntryType(text)}{${key}`);

    usedKeys.add(key);
    dedupIndex.set(dedupKey, key);
    entries.set(key, entry);
    citationMap[id] = key;
  }

  const bib = [...entries.values()].join('\n\n') + '\n';
  return { bib, citationMap, entries };
}

/**
 * Replace footnote refs in body with citation syntax.
 * @param {string} body
 * @param {Record<string, string>} citationMap
 */
export function replaceFootnotesWithCitations(body, citationMap) {
  return body.replace(/\[\^(\d+)\](?!\()/g, (_, id) => {
    const key = citationMap[id];
    return key ? `[@${key}]` : `[^${id}]`;
  }).replace(/(\[@\w+\])(\[@\w+\])/g, '$1; $2')
    .replace(/(\[@\w+\])\s*;?\s*(\[@\w+\])/g, (match, a, b) => {
      // Merge adjacent citations: [@a][@b] -> [@a; @b]
      const keys = match.match(/@(\w+)/g).map((k) => k.slice(1));
      return `[@${keys.join('; @')}]`;
    });
}

/**
 * Merge consecutive [@a][@b] into [@a; @b]
 * @param {string} text
 */
export function mergeAdjacentCitations(text) {
  let prev = '';
  let cur = text;
  while (cur !== prev) {
    prev = cur;
    cur = cur.replace(/(\[@([^;\]]+);\s*@([^\]]+)\])(\[@([^\]]+)\])/g, '[@$2; @$3; @$5]');
    cur = cur.replace(/(\[@([^\]]+)\])(\[@([^\]]+)\])/g, '[@$2; @$4]');
  }
  return cur;
}
