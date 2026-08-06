#!/usr/bin/env node
/**
 * Export markdown/us_china.md + comparison-cards.json → latex/build/ (Overleaf-ready).
 */
import { spawn, spawnSync } from 'node:child_process';
import {
  readFileSync,
  writeFileSync,
  mkdirSync,
  existsSync,
  unlinkSync,
} from 'node:fs';
import { join, dirname } from 'node:path';
import { fileURLToPath } from 'node:url';
import { createHash } from 'node:crypto';
import { prepareMarkdownForLatex } from './lib/markdown-to-latex.mjs';
import { buildComparisonSvgFiles } from './lib/comparison-to-svg.mjs';
import { convertSvgsInDirToPdf } from './lib/convert-svg-to-pdf.mjs';
import { ARTICLE_METADATA, renderMainTex } from './lib/latex-metadata.mjs';
import { detectCJKFont } from './lib/detect-cjk-font.mjs';
import { postprocessBodyTex } from './lib/postprocess-body-tex.mjs';
import { escapeLatex } from './lib/latex-utils.mjs';
import { readAbstractFromFile } from './lib/abstract-from-markdown.mjs';

const __dirname = dirname(fileURLToPath(import.meta.url));
const APP_ROOT = join(__dirname, '..');
const REPO_ROOT = join(APP_ROOT, '..');
const LATEX_DIR = join(REPO_ROOT, 'latex');
const BUILD_DIR = join(LATEX_DIR, 'build');
const FIGURES_DIR = join(BUILD_DIR, 'figures');

const PATHS = {
  markdown: join(REPO_ROOT, 'markdown', 'us_china.md'),
  abstractMd: join(REPO_ROOT, 'markdown', 'abstract.md'),
  bib: join(REPO_ROOT, 'markdown', 'references.bib'),
  comparisonJson: join(APP_ROOT, 'src/content/assets/data/comparison-cards.json'),
  preamble: join(LATEX_DIR, 'preamble.tex'),
  abstractLegacy: join(LATEX_DIR, 'abstract.tex'),
};

function parseArgs(argv) {
  const out = { check: false, pdf: false };
  for (const arg of argv.slice(2)) {
    if (arg === '--check') out.check = true;
    else if (arg === '--pdf') out.pdf = true;
  }
  return out;
}

function hash(content) {
  return createHash('sha256').update(content).digest('hex');
}

function run(command, args = [], options = {}) {
  return new Promise((resolve, reject) => {
    const child = spawn(command, args, { stdio: 'inherit', shell: false, ...options });
    child.on('error', reject);
    child.on('exit', (code) => {
      if (code === 0) resolve();
      else reject(new Error(`${command} ${args.join(' ')} exited with code ${code}`));
    });
  });
}

/** XeLaTeX often exits 1 on rerun warnings even when the PDF is fine. */
function isXeLaTeXLogOk(logPath) {
  if (!existsSync(logPath)) return false;
  const log = readFileSync(logPath, 'utf8');
  if (/^!\s/m.test(log)) return false;
  if (/Emergency stop/.test(log)) return false;
  return true;
}

function runXeLaTeX(args = [], { cwd } = {}) {
  const logPath = join(cwd ?? BUILD_DIR, 'main.log');
  return new Promise((resolve, reject) => {
    const child = spawn('xelatex', args, { stdio: 'inherit', shell: false, cwd });
    child.on('error', reject);
    child.on('exit', (code) => {
      if (code === 0) return resolve();
      if (code === 1 && isXeLaTeXLogOk(logPath)) return resolve();
      reject(new Error(`xelatex ${args.join(' ')} exited with code ${code}`));
    });
  });
}

async function checkPandoc() {
  try {
    await run('pandoc', ['--version'], { stdio: 'pipe' });
    return true;
  } catch {
    return false;
  }
}

function hasTexPackage(filename) {
  const r = spawnSync('kpsewhich', [filename], { encoding: 'utf8' });
  return r.status === 0 && Boolean(r.stdout?.trim());
}

/** @returns {'biber' | 'bibtex'} */
function detectBiblatexBackend() {
  const r = spawnSync('biber', ['--version'], { encoding: 'utf8' });
  return r.status === 0 ? 'biber' : 'bibtex';
}

function assertBiblatexAvailable() {
  if (!hasTexPackage('biblatex.sty')) {
    throw new Error(
      'biblatex is required for LaTeX export. Install: sudo apt-get install texlive-biblatex-extra biber',
    );
  }
}

/** @param {'biber' | 'bibtex'} backend */
function buildBiblatexSetupTex(backend) {
  const opts = [
    `backend=${backend}`,
    'style=numeric-comp',
    'sorting=none',
    'giveninits=true',
    'maxbibnames=99',
    'doi=false',
    'isbn=false',
    'url=true',
  ].join(',');
  return `% biblatex + ${backend}
\\usepackage[${opts}]{biblatex}
\\addbibresource{bibliography.bib}
`;
}

function buildCjkFontTex() {
  const font = detectCJKFont();
  const escaped = escapeLatex(font);
  return `% Auto-detected for this machine (fc-list :lang=zh)
\\setCJKmainfont{${escaped}}
\\setCJKmonofont{${escaped}}[Scale=MatchLowercase]
\\setCJKsansfont{${escaped}}[Scale=MatchLowercase]
`;
}

/** @returns {{ outputs: Map<string, string>, bodyMd: string }} */
function buildOutputs(biblatexBackend) {
  const markdown = readFileSync(PATHS.markdown, 'utf8');
  const bib = readFileSync(PATHS.bib, 'utf8');
  const comparisonData = JSON.parse(readFileSync(PATHS.comparisonJson, 'utf8'));
  const bodyMd = prepareMarkdownForLatex(markdown);

  const outputs = new Map();
  outputs.set(join(BUILD_DIR, 'body.md'), bodyMd);
  outputs.set(join(BUILD_DIR, 'bibliography.bib'), bib);

  const preambleBase = readFileSync(PATHS.preamble, 'utf8');
  const citationMarker = '% CITATION_SETUP_MARKER';
  if (!preambleBase.includes(citationMarker)) {
    throw new Error(`preamble.tex must contain ${citationMarker}`);
  }
  outputs.set(
    join(BUILD_DIR, 'preamble.tex'),
    preambleBase.replace(citationMarker, buildBiblatexSetupTex(biblatexBackend)),
  );
  outputs.set(join(BUILD_DIR, 'cjk-font.tex'), buildCjkFontTex());
  outputs.set(join(BUILD_DIR, 'main.tex'), renderMainTex(ARTICLE_METADATA));
  const abstractFromMd = readAbstractFromFile(PATHS.abstractMd);
  let abstractTex = abstractFromMd.tex;
  if (!abstractTex && existsSync(PATHS.abstractLegacy)) {
    abstractTex = readFileSync(PATHS.abstractLegacy, 'utf8');
  }
  if (abstractTex) {
    outputs.set(join(BUILD_DIR, 'abstract.tex'), abstractTex);
  }

  const figureFiles = buildComparisonSvgFiles(comparisonData);
  for (const [name, content] of figureFiles) {
    outputs.set(join(FIGURES_DIR, name), content);
  }

  return { outputs };
}

async function runPandoc(bodyMdPath, bodyTexPath) {
  const args = [
    bodyMdPath,
    '-o',
    bodyTexPath,
    '--from=markdown+raw_tex+tex_math_dollars-yaml_metadata_block',
    '--to=latex',
    '--number-sections',
    '--shift-heading-level-by=-1',
    '--wrap=preserve',
  ];
  await run('pandoc', args);
  const raw = readFileSync(bodyTexPath, 'utf8');
  writeFileSync(bodyTexPath, postprocessBodyTex(raw), 'utf8');
}

async function runBibliographyTool(backend) {
  if (backend === 'biber') {
    console.log('  biber…');
    await run('biber', ['main'], { cwd: BUILD_DIR });
    return;
  }
  console.log('  bibtex…');
  await run('bibtex', ['main'], { cwd: BUILD_DIR });
}

async function runXeLaTeXPdf(backend) {
  const pdfPath = join(BUILD_DIR, 'main.pdf');
  const xdvPath = join(BUILD_DIR, 'main.xdv');
  const texArgs = ['-interaction=nonstopmode', '-file-line-error', 'main.tex'];

  console.log('  xelatex pass 1/3…');
  await runXeLaTeX(texArgs, { cwd: BUILD_DIR });

  await runBibliographyTool(backend);

  console.log('  xelatex pass 2/3…');
  await runXeLaTeX(texArgs, { cwd: BUILD_DIR });
  console.log('  xelatex pass 3/3…');
  await runXeLaTeX(texArgs, { cwd: BUILD_DIR });

  if (!existsSync(pdfPath)) {
    throw new Error(`PDF was not created at ${pdfPath}. See latex/build/main.log`);
  }
  try {
    unlinkSync(xdvPath);
  } catch {
    /* optional cleanup */
  }
}

function removeStaleHubFigures() {
  for (const ext of ['svg', 'pdf', 'png', 'tex']) {
    const stale = join(FIGURES_DIR, `comparison-overview.${ext}`);
    if (existsSync(stale)) {
      try {
        unlinkSync(stale);
      } catch {
        /* ignore */
      }
    }
  }
}

async function exportLatex(options) {
  if (!existsSync(PATHS.markdown)) {
    throw new Error(`Missing ${PATHS.markdown}`);
  }
  if (!existsSync(PATHS.comparisonJson)) {
    throw new Error(`Missing ${PATHS.comparisonJson}`);
  }

  assertBiblatexAvailable();
  const biblatexBackend = detectBiblatexBackend();
  if (options.pdf && biblatexBackend === 'bibtex') {
    console.warn(
      'Note: biber not found; using biblatex+bibtex. Install biber for best CJK bibliography support.',
    );
  }

  mkdirSync(BUILD_DIR, { recursive: true });
  mkdirSync(FIGURES_DIR, { recursive: true });
  removeStaleHubFigures();

  const { outputs } = buildOutputs(biblatexBackend);

  if (options.check) {
    let stale = false;
    for (const [path, content] of outputs) {
      if (!existsSync(path)) {
        console.error(`Missing generated file: ${path}`);
        stale = true;
        continue;
      }
      if (hash(readFileSync(path, 'utf8')) !== hash(content)) {
        console.error(`Stale: ${path}`);
        stale = true;
      }
    }
    const bodyTex = join(BUILD_DIR, 'body.tex');
    if (!existsSync(bodyTex)) {
      console.error(`Missing: ${bodyTex} (run export without --check)`);
      stale = true;
    }
    if (stale) {
      console.error('\nRun: npm run export:latex');
      process.exit(1);
    }
    console.log('LaTeX export check passed.');
    return;
  }

  for (const [path, content] of outputs) {
    writeFileSync(path, content, 'utf8');
  }

  console.log('> Converting comparison SVGs → high-res PNG + PDF…');
  try {
    await convertSvgsInDirToPdf(FIGURES_DIR);
  } catch (err) {
    console.error(String(err.message || err));
    console.error('Install @resvg/resvg-js: npm install (in app/)');
    process.exit(1);
  }

  const bodyMdPath = join(BUILD_DIR, 'body.md');
  const bodyTexPath = join(BUILD_DIR, 'body.tex');

  const hasPandoc = await checkPandoc();
  if (!hasPandoc) {
    console.error('Pandoc is required for LaTeX export.');
    console.error('  Ubuntu/WSL: sudo apt-get install pandoc');
    console.error('  macOS: brew install pandoc');
    console.error('Figure SVGs were written; install Pandoc and re-run.');
    process.exit(1);
  }

  console.log('> Converting body.md → body.tex (Pandoc)…');
  await runPandoc(bodyMdPath, bodyTexPath);
  console.log(`  wrote ${bodyTexPath}`);

  console.log(`> Wrote LaTeX bundle: ${BUILD_DIR}/`);

  if (options.pdf) {
    try {
      await run('xelatex', ['--version'], { stdio: 'pipe' });
    } catch {
      console.error('xelatex not found. Install: sudo apt-get install texlive-xetex texlive-lang-chinese');
      process.exit(1);
    }
    const bibTool = biblatexBackend === 'biber' ? 'biber' : 'bibtex';
    try {
      await run(bibTool, ['--version'], { stdio: 'pipe' });
    } catch {
      console.error(
        `${bibTool} not found. Install: sudo apt-get install ${bibTool === 'biber' ? 'biber' : 'texlive-bibtex-extra'}`,
      );
      process.exit(1);
    }
    const cjkFont = detectCJKFont();
    console.log(`> Compiling PDF (XeLaTeX + ${bibTool}, CJK font: ${cjkFont})…`);
    await runXeLaTeXPdf(biblatexBackend);
    console.log(`  wrote ${join(BUILD_DIR, 'main.pdf')}`);
  }
}

const options = parseArgs(process.argv);
exportLatex(options).catch((err) => {
  console.error(err.message || err);
  process.exit(1);
});
