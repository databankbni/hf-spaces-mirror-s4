#!/usr/bin/env node
/**
 * One-time migration: footnotes → BibTeX + [@citekey] in markdown/us_china.md
 */
import { readFileSync, writeFileSync, existsSync, mkdirSync } from 'fs';
import { join, dirname } from 'path';
import { fileURLToPath } from 'url';
import {
  splitBodyAndFootnotes,
  buildBibliography,
  replaceFootnotesWithCitations,
  mergeAdjacentCitations,
} from './lib/footnotes-to-bib.mjs';
import { prepareMarkdownForMdx } from './lib/markdown-to-mdx.mjs';

const __dirname = dirname(fileURLToPath(import.meta.url));
const ROOT = join(__dirname, '..', '..');
const MD_PATH = join(ROOT, 'markdown', 'us_china.md');
const BIB_PATH = join(ROOT, 'markdown', 'references.bib');
const MAP_PATH = join(ROOT, 'markdown', 'citation-map.json');

function main() {
  if (!existsSync(MD_PATH)) {
    console.error(`Missing ${MD_PATH}`);
    process.exit(1);
  }

  const raw = readFileSync(MD_PATH, 'utf8');
  const { body, footnotes } = splitBodyAndFootnotes(raw);

  if (footnotes.size === 0) {
    console.log('No footnotes found — already migrated?');
    process.exit(0);
  }

  console.log(`Parsing ${footnotes.size} footnotes...`);
  const { bib, citationMap } = buildBibliography(footnotes);

  let newBody = replaceFootnotesWithCitations(body, citationMap);
  newBody = mergeAdjacentCitations(newBody);
  newBody = prepareMarkdownForMdx(newBody);

  mkdirSync(join(ROOT, 'markdown'), { recursive: true });
  writeFileSync(BIB_PATH, bib);
  writeFileSync(MAP_PATH, JSON.stringify(citationMap, null, 2) + '\n');
  writeFileSync(MD_PATH, newBody);

  const deduped = new Set(Object.values(citationMap)).size;
  console.log(`Wrote ${BIB_PATH} (${deduped} unique entries)`);
  console.log(`Wrote ${MAP_PATH}`);
  console.log(`Updated ${MD_PATH}`);
}

main();
