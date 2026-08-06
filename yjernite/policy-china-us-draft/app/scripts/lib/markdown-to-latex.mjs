/**
 * Transform markdown/us_china.md into Pandoc-ready LaTeX export markdown.
 */
import { ensureCitationSpacing, escapeCurrencyDollars } from './markdown-to-mdx.mjs';
import { escapeLatex } from './latex-utils.mjs';

const SECTION_ANCHOR_RULES = [
  { pattern: /^## Introduction\s*$/m, anchor: '{#sec:introduction}' },
  { pattern: /^## I\.[^\n]*/m, anchor: '{#sec:part-i}' },
  { pattern: /^## II\.[^\n]*/m, anchor: '{#sec:part-ii}' },
  { pattern: /^## III\.[^\n]*/m, anchor: '{#sec:part-iii}' },
  { pattern: /^## Conclusion\s*$/m, anchor: '{#sec:conclusion}' },
];

/**
 * @param {string} content
 */
export function prepareMarkdownForLatex(content) {
  let out = content;

  out = replaceHtmlEmbed(out);
  out = replaceInlineFigures(out);
  out = replaceAccordions(out);
  out = addSectionAnchors(out);
  out = stripManualSectionPrefixes(out);
  out = fixPartLinks(out);
  out = stripWebOnlyCopy(out);

  out = ensureCitationSpacing(out);
  out = replacePandocCitations(out);
  out = escapeCurrencyDollars(out);

  return out.trim() + '\n';
}

/**
 * Pandoc [@key] / [@a; @b] → \\cite{...} for biblatex (no citeproc).
 * @param {string} text
 */
function replacePandocCitations(text) {
  return text.replace(/\[(@[^\]]+)\]/g, (_, inner) => {
    const keys = [];
    for (const m of inner.matchAll(/@([A-Za-z0-9_:./-]+)/g)) {
      keys.push(m[1]);
    }
    if (!keys.length) return `[${inner}]`;
    return `\\cite{${keys.join(',')}}`;
  });
}

function replaceHtmlEmbed(text) {
  const embedRe = /<HtmlEmbed[\s\S]*?\/>/i;
  return text.replace(embedRe, '');
}

function replaceInlineFigures(text) {
  const figureRe =
    /<figure class="comparison-inline-figure">\s*<div class="comparison-inline-slot" data-card="(card-\d+)"><\/div>\s*<figcaption class="html-embed__desc">([\s\S]*?)<\/figcaption>\s*<\/figure>/gi;

  return text.replace(figureRe, (_, cardId, caption) => {
    const cap = escapeLatex(caption.trim());
    return `
\\begin{figure}[htbp]
\\centering
\\includegraphics[width=\\linewidth,keepaspectratio]{figures/${cardId}.pdf}
\\caption{${cap}}
\\label{fig:${cardId}}
\\end{figure}
`;
  });
}

function replaceAccordions(text) {
  const accordionRe = /<Accordion title="([^"]+)">\s*([\s\S]*?)\s*<\/Accordion>/gi;
  return text.replace(accordionRe, (_, title, body) => {
    const trimmed = body.trim();
    const parts = trimmed.split(/\n\n+/);
    const first = parts[0] ?? '';
    const rest = parts.slice(1).join('\n\n');
    const inline = `\\glossaryentry{${escapeLatex(title)}} ${first}`;
    return rest ? `${inline}\n\n${rest}\n` : `${inline}\n`;
  });
}

function addSectionAnchors(text) {
  let out = text;
  for (const { pattern, anchor } of SECTION_ANCHOR_RULES) {
    out = out.replace(pattern, (line) => `${line.trimEnd()} ${anchor}`);
  }
  return out;
}

/** Remove manual I. / II.A. prefixes so LaTeX numbering is not duplicated. */
function stripManualSectionPrefixes(text) {
  return text
    .replace(/^## (?:I|II|III)\.\s+/gm, '## ')
    .replace(/^### (?:II|III)\.[A-Z]\.\s+/gm, '### ')
    .replace(/^#### (?:II|III)\.[A-Z]\.\d+\.\s+/gm, '#### ')
    .replace(/^##### (?:II|III)\.[A-Z]\.\d+\.[a-z]\.\s+/gm, '##### ');
}

function fixPartLinks(text) {
  return text
    .replace(
      /\*\*\[Part I\]\(#i-governance-frameworks-for-chinas-ai-strategy\)\*\*/gi,
      '**[Part I](#sec:part-i)**',
    )
    .replace(
      /\*\*\[Part II\]\(#ii-building-up-ai-energy-compute-and-data\)\*\*/gi,
      '**[Part II](#sec:part-ii)**',
    )
    .replace(
      /\*\*\[Part III\]\(#iii-addressing-new-market-power-factors-and-data-risks-of-ai\)\*\*/gi,
      '**[Part III](#sec:part-iii)**',
    );
}

function stripWebOnlyCopy(text) {
  return text;
}
