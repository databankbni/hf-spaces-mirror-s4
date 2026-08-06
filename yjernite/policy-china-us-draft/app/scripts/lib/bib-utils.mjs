/**
 * BibTeX parsing, cleaning, and app export helpers.
 */

/** @typedef {{ key: string, type: string, fields: Map<string, string> }} BibEntry */

/**
 * @param {string} bib
 * @returns {BibEntry[]}
 */
export function parseBibEntries(bib) {
  const entries = [];
  const chunks = bib.split(/\n(?=@)/).filter(Boolean);
  for (const chunk of chunks) {
    const header = chunk.match(/^@(\w+)\{([^,\s]+),+/);
    if (!header) continue;
    const [, type, key] = header;
    const fields = new Map();
    const fieldRe = /^\s*(\w+)\s*=\s*\{((?:[^{}]|\{[^{}]*\})*)\}\s*,?\s*$/gm;
    let m;
    while ((m = fieldRe.exec(chunk)) !== null) {
      fields.set(m[1].toLowerCase(), m[2]);
    }
    entries.push({ key: key.trim(), type, fields });
  }
  return entries;
}

/**
 * @param {BibEntry} entry
 * @returns {string}
 */
export function serializeBibEntry(entry) {
  const order = [
    'title',
    'author',
    'year',
    'journal',
    'howpublished',
    'institution',
    'url',
    'doi',
    'note',
  ];
  const fieldLines = [];
  const seen = new Set();
  for (const name of order) {
    if (entry.fields.has(name)) {
      fieldLines.push(`  ${name.padEnd(6)} = {${entry.fields.get(name)}}`);
      seen.add(name);
    }
  }
  for (const [name, value] of entry.fields) {
    if (!seen.has(name)) fieldLines.push(`  ${name.padEnd(6)} = {${value}}`);
  }
  return `@${entry.type}{${entry.key},\n${fieldLines.join(',\n')}\n}\n`;
}

/**
 * @param {BibEntry[]} entries
 * @returns {string}
 */
export function serializeBibliography(entries) {
  return entries.map(serializeBibEntry).join('\n');
}

/**
 * Strip footnote debris from titles and notes.
 * @param {string} s
 */
export function cleanBibliographicText(s) {
  if (!s) return s;
  return s
    .replace(/,?\s*available at\s*\[https?:\/\/[^\]]+\]/gi, '')
    .replace(/,?\s*available at\s+https?:\/\/\S+/gi, '')
    .replace(/\s*\[https?:\/\/[^\]]+\]\s*/gi, ' ')
    .replace(/,\s*U\.S\.,\s*\[[^\]]+\]/gi, '')
    .replace(/\s+/g, ' ')
    .trim();
}

/**
 * @param {string} url
 */
export function inferAuthorFromUrl(url) {
  if (!url) return null;
  let host;
  try {
    host = new URL(url).hostname.replace(/^www\./, '');
  } catch {
    return null;
  }
  const rules = [
    [/reuters\.com/i, 'Reuters'],
    [/bloomberg\.com/i, 'Bloomberg'],
    [/cnbc\.com/i, 'CNBC'],
    [/whitehouse\.gov/i, 'White House'],
    [/nist\.gov/i, 'NIST'],
    [/ftc\.gov/i, 'Federal Trade Commission'],
    [/justice\.gov/i, 'U.S. Department of Justice'],
    [/gao\.gov/i, 'U.S. Government Accountability Office'],
    [/gov\.cn|nda\.gov\.cn|cac\.gov\.cn|npc\.gov\.cn/i, 'Government of China'],
    [/mfa\.gov\.cn|fmprc\.gov\.cn/i, 'Ministry of Foreign Affairs of China'],
    [/digichina\.stanford\.edu/i, 'DigiChina'],
    [/cfr\.org/i, 'Council on Foreign Relations'],
    [/meta\.com|about\.fb\.com/i, 'Meta'],
    [/intel\.com/i, 'Intel'],
    [/europa\.eu|ec\.europa\.eu/i, 'European Commission'],
    [/chinadaily\.com\.cn/i, 'China Daily'],
    [/theinformation\.com/i, 'The Information'],
    [/foreignpolicy\.com/i, 'Foreign Policy'],
    [/lexology\.com/i, 'Lexology'],
    [/skadden\.com/i, 'Skadden, Arps, Slate, Meagher & Flom LLP'],
    [/weride\.ai/i, 'WeRide'],
    [/z\.ai/i, 'Zhipu AI'],
    [/openai\.com/i, 'OpenAI'],
    [/politico\.com/i, 'Politico'],
    [/leginfo\.legislature\.ca\.gov/i, 'California Legislature'],
    [/leg\.colorado\.gov/i, 'Colorado General Assembly'],
    [/xinhuanet\.com/i, 'Xinhua'],
    [/reuters\.com/i, 'Reuters'],
  ];
  for (const [re, author] of rules) {
    if (re.test(host) || re.test(url)) return author;
  }
  return null;
}

/**
 * @param {string} url
 */
export function inferVenueFromUrl(url) {
  const author = inferAuthorFromUrl(url);
  if (!author) return null;
  if (/reuters|bloomberg|cnbc|chinadaily|politico|theinformation|foreignpolicy|xinhuanet/i.test(url)) {
    return author;
  }
  return null;
}

/**
 * @param {string} bib
 */
export function ensureBibYears(bib) {
  const entries = parseBibEntries(bib);
  for (const entry of entries) {
    if (!entry.fields.has('year')) {
      entry.fields.set('year', extractBestYearFromEntry(entry));
    }
    const year = entry.fields.get('year');
    if (year === 'n.d.' || year === 'nd') {
      entry.fields.set('year', extractBestYearFromEntry(entry));
    }
    // MDPI URL false positive (2071-1050 journal id)
    if (year === '2071') {
      entry.fields.set('year', extractBestYearFromEntry(entry));
    }
  }
  return serializeBibliography(entries);
}

/**
 * @param {BibEntry} entry
 */
function extractBestYearFromEntry(entry) {
  const blob = [...entry.fields.values()].join(' ');
  const url = entry.fields.get('url') || '';
  const urlYear = url.match(/\/(20[0-3]\d)[01]\d\//);
  if (urlYear) return urlYear[1];
  const years = [...blob.matchAll(/\b(19[89]\d|20[0-3]\d)\b/g)].map((m) => m[1]);
  if (years.length) return years[years.length - 1];
  return '2025';
}

/**
 * @param {string} bib
 */
export function escapeBibCurrencyDollars(bib) {
  return bib.replace(/(?<!\\)\$(?=\d)/g, '\\$');
}

/**
 * Apply static cleanup before export / enrichment.
 * @param {string} bib
 */
export function cleanBibliography(bib) {
  const entries = parseBibEntries(bib);
  const dropKeys = new Set(['nistglobalgovernancend']);
  const filtered = entries.filter((e) => !dropKeys.has(e.key.toLowerCase()));

  for (const entry of filtered) {
    const title = entry.fields.get('title');
    if (title) entry.fields.set('title', cleanBibliographicText(title));

    const note = entry.fields.get('note');
    if (note) entry.fields.set('note', cleanBibliographicText(note));

    const url = entry.fields.get('url');
    const author = entry.fields.get('author') || '';
    if (/^\{?\{?Unknown\}?\}?$/i.test(author.replace(/[{}]/g, ''))) {
      const inferred = inferAuthorFromUrl(url || '');
      if (inferred) entry.fields.set('author', `{${inferred}}`);
    }

    // Fix misattributed authors
    if (entry.key === 'nistRegulationsAdministrationnd') {
      entry.fields.set('author', '{State Council of China}');
    }
    if (entry.key === 'intelInternationalArtificial2025') {
      entry.fields.set('author', '{Cyberspace Administration of China}');
    }

    const venue = inferVenueFromUrl(url || '');
    if (venue && !entry.fields.has('journal')) {
      entry.fields.set('journal', venue);
      if (entry.type === 'misc' && /reuters|bloomberg|cnbc|chinadaily|politico|xinhuanet/i.test(url || '')) {
        entry.type = 'article';
      }
    }

    if (entry.key === 'the2025GlobalGovernance2025') {
      entry.fields.set('author', "{Ministry of Foreign Affairs of China}");
      entry.fields.set('title', 'Global AI Governance Action Plan');
    }
    if (entry.key === 'thenatlTrinityRegulationsnd') {
      entry.fields.set('title', 'Measures for the Administration of Public Data Authorization');
      entry.fields.set('author', '{National Data Administration of China}');
    }
  }

  return serializeBibliography(filtered);
}

/**
 * @param {string} bib
 */
export function prepareBibliographyForApp(bib) {
  return escapeBibCurrencyDollars(ensureBibYears(cleanBibliography(bib)));
}
