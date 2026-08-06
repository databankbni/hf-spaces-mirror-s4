#!/usr/bin/env node
/**
 * Sync markdown/us_china.md + markdown/references.bib → Astro content.
 */
import { readFileSync, writeFileSync, existsSync, mkdirSync } from 'fs';
import { join, dirname } from 'path';
import { fileURLToPath } from 'url';
import { createHash } from 'crypto';
import { splitIntoChapters, prepareMarkdownForMdxOutput } from './lib/markdown-to-mdx.mjs';
import { prepareBibliographyForApp } from './lib/bib-utils.mjs';
import { readAbstractFromFile } from './lib/abstract-from-markdown.mjs';

const __dirname = dirname(fileURLToPath(import.meta.url));
const APP_ROOT = join(__dirname, '..');
const REPO_ROOT = join(APP_ROOT, '..');

const PATHS = {
  markdown: join(REPO_ROOT, 'markdown', 'us_china.md'),
  abstractMd: join(REPO_ROOT, 'markdown', 'abstract.md'),
  abstractJson: join(APP_ROOT, 'src', 'content', 'abstract.json'),
  bib: join(REPO_ROOT, 'markdown', 'references.bib'),
  appBib: join(APP_ROOT, 'src', 'content', 'bibliography.bib'),
  chaptersDir: join(APP_ROOT, 'src', 'content', 'chapters', 'us-china'),
  article: join(APP_ROOT, 'src', 'content', 'article.mdx'),
};

const CHAPTER_FILES = [
  { key: 'introduction', file: 'introduction.mdx', component: 'Introduction' },
  { key: 'part-i', file: 'part-i.mdx', component: 'PartI' },
  { key: 'part-ii', file: 'part-ii.mdx', component: 'PartII' },
  { key: 'part-iii', file: 'part-iii.mdx', component: 'PartIII' },
  { key: 'conclusion', file: 'conclusion.mdx', component: 'Conclusion' },
];

const ARTICLE_BODY_FILE = 'article-body.mdx';
const ARTICLE_BODY_COMPONENT = 'ArticleBody';

const ARTICLE_FRONTMATTER = `---
title: "China's AI Policies: Overview and US Comparisons"
subtitle: "Similar ambitions, different strategies for AI preeminence"
description: "An overview of recent Chinese AI regulatory and organizational developments with US comparisons."
authors:
  - name: "Yacine Jernite"
    affiliations: [1]
  - name: "Liuya Chen"
    affiliations: [2]
  - name: "Pinrui Mao"
    affiliations: [2]
  - name: "Jinzhao Yu"
    affiliations: [2]
  - name: "Yuxin Fu"
    affiliations: [2]
  - name: "Adina Yakefu"
    affiliations: [1]
  - name: "Bruna Trevellin"
    affiliations: [1]
affiliations:
  - name: "Hugging Face"
    url: "https://huggingface.co"
  - name: "NYU"
    url: "https://nyu.edu"
published: "TBD"
template: "article"
banner: "comparison-index.html"
tableOfContentsAutoCollapse: true
showPdf: false
tags:
  - ai-policy
  - china
  - us-comparison
---`;

/** MDX component imports prepended when tags appear in chapter source markdown */
const CHAPTER_COMPONENT_IMPORTS = [
  { tag: '<Accordion', line: "import Accordion from '../../../components/Accordion.astro';" },
  { tag: '<HtmlEmbed', line: "import HtmlEmbed from '../../../components/HtmlEmbed.astro';" },
];

function prepareChapterMdx(content) {
  let body = prepareMarkdownForMdxOutput(content?.trim() || '');
  const imports = CHAPTER_COMPONENT_IMPORTS.filter(({ tag }) => body.includes(tag)).map(
    ({ line }) => line,
  );
  if (!imports.length) return body;
  return `${imports.join('\n')}\n\n${body}`;
}

function parseArgs() {
  return { check: process.argv.includes('--check') };
}

function hash(content) {
  return createHash('sha256').update(content).digest('hex');
}

function buildArticleMdx() {
  return `${ARTICLE_FRONTMATTER}

import ArticleAbstract from "../components/ArticleAbstract.astro";
import ${ARTICLE_BODY_COMPONENT} from "./chapters/us-china/${ARTICLE_BODY_FILE.replace('.mdx', '')}.mdx";

<ArticleAbstract />

<${ARTICLE_BODY_COMPONENT} />
`;
}

function buildArticleBodyMdx(fullMarkdown) {
  const imports = [
    ...new Set(
      CHAPTER_COMPONENT_IMPORTS.filter(({ tag }) => fullMarkdown.includes(tag)).map(({ line }) => line),
    ),
  ];
  const body = `${imports.join('\n')}${imports.length ? '\n\n' : ''}${fullMarkdown}\n\n[^ref]\n`;
  return body;
}

function sync() {
  const { check } = parseArgs();

  if (!existsSync(PATHS.markdown)) {
    console.error(`Missing source: ${PATHS.markdown}`);
    process.exit(1);
  }
  if (!existsSync(PATHS.bib)) {
    console.error(`Missing bibliography: ${PATHS.bib}`);
    console.error('Run: node scripts/migrate-footnotes.mjs (if not yet migrated)');
    process.exit(1);
  }
  if (!existsSync(PATHS.abstractMd)) {
    console.error(`Missing abstract: ${PATHS.abstractMd}`);
    process.exit(1);
  }

  const markdown = readFileSync(PATHS.markdown, 'utf8');
  const { paragraphs: abstractParagraphs } = readAbstractFromFile(PATHS.abstractMd);
  const bib = readFileSync(PATHS.bib, 'utf8');
  const sections = splitIntoChapters(markdown);
  const fullBody = [
    sections.introduction,
    sections['part-i'],
    sections['part-ii'],
    sections['part-iii'],
    sections.conclusion,
  ]
    .filter(Boolean)
    .map((s) => prepareMarkdownForMdxOutput(s.trim()))
    .join('\n\n');

  const outputs = new Map();

  for (const { key, file } of CHAPTER_FILES) {
    const content = sections[key];
    if (!content?.trim()) {
      console.warn(`Warning: empty section "${key}"`);
    }
    outputs.set(join(PATHS.chaptersDir, file), prepareChapterMdx(content?.trim() || `## ${key}`));
  }

  outputs.set(
    join(PATHS.chaptersDir, ARTICLE_BODY_FILE),
    buildArticleBodyMdx(fullBody.trim()),
  );
  outputs.set(PATHS.appBib, prepareBibliographyForApp(bib));
  outputs.set(PATHS.article, buildArticleMdx());
  outputs.set(PATHS.abstractJson, `${JSON.stringify({ paragraphs: abstractParagraphs }, null, 2)}\n`);

  if (check) {
    let stale = false;
    for (const [path, content] of outputs) {
      if (!existsSync(path)) {
        console.error(`Missing generated file: ${path}`);
        stale = true;
        continue;
      }
      const existing = readFileSync(path, 'utf8');
      if (hash(existing) !== hash(content)) {
        console.error(`Stale: ${path}`);
        stale = true;
      }
    }
    if (stale) {
      console.error('\nRun: npm run content:sync');
      process.exit(1);
    }
    console.log('Content sync check passed.');
    return;
  }

  mkdirSync(PATHS.chaptersDir, { recursive: true });

  for (const [path, content] of outputs) {
    writeFileSync(path, content);
    console.log(`  wrote ${path.replace(REPO_ROOT + '/', '')}`);
  }

  console.log('Content sync complete.');
}

sync();
