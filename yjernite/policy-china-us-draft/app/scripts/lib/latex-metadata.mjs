/**
 * Article metadata for LaTeX main.tex from article.mdx frontmatter.
 */
import { readFileSync } from 'node:fs';
import { join, dirname } from 'node:path';
import { fileURLToPath } from 'node:url';
import { escapeLatex } from './latex-utils.mjs';

const __dirname = dirname(fileURLToPath(import.meta.url));
const ARTICLE_PATH = join(__dirname, '../../src/content/article.mdx');

function parseAuthorsBlock(fm) {
  const m = fm.match(/^authors:\r?\n([\s\S]*?)\r?\naffiliations:\r?\n/m);
  if (!m) return [];
  const authors = [];
  let current = null;
  for (const line of m[1].split(/\r?\n/)) {
    const nameM = line.match(/^\s*-\s*name:\s*"(.+)"\s*$/);
    if (nameM) {
      if (current) authors.push(current);
      current = { name: nameM[1], affiliations: [1] };
      continue;
    }
    if (!current) continue;
    const affM = line.match(/^\s*affiliations:\s*\[([^\]]+)\]/);
    if (affM) {
      current.affiliations = affM[1].split(',').map((n) => Number(n.trim()));
      continue;
    }
    const emailM = line.match(/^\s*email:\s*"(.+)"/);
    if (emailM) current.email = emailM[1];
  }
  if (current) authors.push(current);
  return authors;
}

function parseAffiliationsBlock(fm) {
  const m = fm.match(/^affiliations:\r?\n([\s\S]*?)\r?\npublished:/m);
  if (!m) return [];
  const affiliations = [];
  for (const [, name] of m[1].matchAll(/^\s*-\s*name:\s*"(.+?)"/gm)) {
    affiliations.push(name);
  }
  return affiliations;
}

function parseFrontmatter(mdx) {
  const m = mdx.match(/^---\r?\n([\s\S]*?)\r?\n---/);
  if (!m) return {};
  const fm = m[1];
  const title = fm.match(/^title:\s*"(.+)"\s*$/m)?.[1] ?? fm.match(/^title:\s*(.+)\s*$/m)?.[1];
  const subtitle = fm.match(/^subtitle:\s*"(.+)"\s*$/m)?.[1];
  const authors = parseAuthorsBlock(fm);
  const affiliations = parseAffiliationsBlock(fm);
  return { title, subtitle, authors, affiliations };
}

const parsed = parseFrontmatter(readFileSync(ARTICLE_PATH, 'utf8'));

const DEFAULT_AUTHORS = [
  { name: 'Yacine Jernite', affiliations: [1], email: 'yacine@huggingface.co' },
  { name: 'Liuya Chen', affiliations: [2] },
  { name: 'Pinrui Mao', affiliations: [2] },
  { name: 'Jinzhao Yu', affiliations: [2] },
  { name: 'Yuxin Fu', affiliations: [2] },
  { name: 'Adina Yakefu', affiliations: [1] },
  { name: 'Bruna Trevellin', affiliations: [1] },
];

export const ARTICLE_METADATA = {
  title: parsed.title ?? "China's AI Policies: Overview and US Comparisons",
  subtitle: parsed.subtitle ?? 'Similar ambitions, different strategies for AI preeminence',
  authors: parsed.authors?.length ? parsed.authors : DEFAULT_AUTHORS,
  affiliations: parsed.affiliations?.length ? parsed.affiliations : ['Hugging Face', 'NYU'],
};

/**
 * @param {typeof ARTICLE_METADATA} meta
 */
function renderTitlePage(meta) {
  const affIndicesUsed = new Set();
  for (const author of meta.authors) {
    for (const idx of author.affiliations ?? [1]) {
      affIndicesUsed.add(idx);
    }
  }
  const showAffSupers = affIndicesUsed.size > 1;

  const corresponding = meta.authors.filter((a) => a.email);
  const corrMarkByName = new Map();
  if (corresponding.length === 1) {
    corrMarkByName.set(corresponding[0].name, '*');
  } else if (corresponding.length > 1) {
    corresponding.forEach((a, i) => corrMarkByName.set(a.name, String.fromCharCode(97 + i)));
  }

  const authorParts = meta.authors.map((author, i) => {
    const affs = author.affiliations ?? [1];
    const supers = showAffSupers ? affs.join(',') : '';
    const corr = corrMarkByName.get(author.name) ?? '';
    const mark = `${supers}${corr}`;
    const markTex = mark ? `\\textsuperscript{${mark}}` : '';
    const sep = i < meta.authors.length - 1 ? ', ' : '';
    return `${escapeLatex(author.name)}${markTex}${sep}`;
  });

  const affParts = meta.affiliations.map((name, i) => {
    const idx = i + 1;
    if (!affIndicesUsed.has(idx)) return '';
    const sep = i < meta.affiliations.length - 1 ? '\\quad ' : '';
    return `\\textsuperscript{${idx}}${escapeLatex(name)}${sep}`;
  }).filter(Boolean);

  let corrLine = '';
  if (corresponding.length === 1) {
    const email = escapeLatex(corresponding[0].email);
    corrLine = `\\par\\vspace{0.35em}{\\small \\textsuperscript{*}Corresponding author: \\texttt{${email}}}`;
  } else if (corresponding.length > 1) {
    const parts = corresponding.map((a, i) => {
      const mark = String.fromCharCode(97 + i);
      return `\\textsuperscript{${mark}}\\texttt{${escapeLatex(a.email)}}`;
    });
    corrLine = `\\par\\vspace{0.35em}{\\small Corresponding authors: ${parts.join(', ')}}`;
  }

  return `\\begin{center}
{\\LARGE\\bfseries ${escapeLatex(meta.title)}\\par}
\\vspace{0.55em}
{\\large ${escapeLatex(meta.subtitle)}\\par}
\\vspace{1.35em}
{\\normalsize ${authorParts.join('')}\\par}
\\vspace{0.45em}
{\\small\\itshape ${affParts.join('')}${corrLine}}
\\end{center}
\\vspace{1.75em}`;
}

/**
 * @param {typeof ARTICLE_METADATA} meta
 */
export function renderMainTex(meta = ARTICLE_METADATA) {
  return `\\documentclass[11pt,a4paper]{article}
\\input{preamble.tex}

\\begin{document}
${renderTitlePage(meta)}
\\begin{abstract}
\\input{abstract.tex}
\\end{abstract}
\\tableofcontents
\\newpage

\\input{body.tex}

\\printbibliography[heading=bibintoc,title={References}]

\\end{document}
`;
}
