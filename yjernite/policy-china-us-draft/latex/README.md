# LaTeX PDF export

Export the US–China policy report to a print-ready PDF from the same sources as the web article.

## Quick start

```bash
cd app
npm install
npm run export:latex:pdf
```

Output: `latex/build/main.pdf` (and an Overleaf-ready folder at `latex/build/`).

## Prerequisites

| Tool | Install (Ubuntu/WSL) |
|------|----------------------|
| Node.js | ≥ 22.12 |
| Pandoc | `sudo apt-get install pandoc` |
| XeLaTeX | `sudo apt-get install texlive-xetex texlive-lang-chinese` |
| biblatex + Biber | `sudo apt-get install texlive-biblatex-extra biber` |
| librsvg (PDF figures) | `sudo apt-get install librsvg2-bin` |
| CJK fonts | `sudo apt-get install fonts-noto-cjk` |

## Commands

| Command | Description |
|---------|-------------|
| `npm run export:latex` | Generate `latex/build/` (figures, body.tex, bibliography) |
| `npm run export:latex:pdf` | Export and compile PDF locally |
| `npm run export:latex:check` | Fail if generated files are stale vs sources |

## Editable sources

| File | Purpose |
|------|---------|
| `markdown/abstract.md` | Abstract text (web + PDF; synced to `app/src/content/abstract.json`) |
| `latex/preamble.tex` | Static preamble (`% CITATION_SETUP_MARKER` injected at export) |
| `markdown/us_china.md` | Report body |
| `markdown/references.bib` | Bibliography |
| `app/src/content/article.mdx` | Title, authors, affiliations, email |
| `app/src/content/assets/data/comparison-cards.json` | Card figure content |

## Overleaf

1. Run `npm run export:latex` locally.
2. Zip and upload `latex/build/`.
3. Set main document to `main.tex`, compiler **XeLaTeX**, bibliography tool **Biber**.
4. If Chinese glyphs are missing, replace `cjk-font.tex` with the contents of `latex/cjk-font.overleaf.tex`.

## Figure pipeline

Comparison card figures are generated from `comparison-cards.json` as SVG, then:

1. Rasterized to **2460px-wide PNG** with `@resvg/resvg-js` (system fonts + CJK via fontconfig).
2. Converted to **vector PDF** with `rsvg-convert` when `librsvg2-bin` is installed.

LaTeX prefers `figures/*.pdf`, falling back to `figures/*.png`.

Citations are converted to `\cite{key}` in `body.md` and resolved with **biblatex** + **Biber** (`numeric-comp`, `[n]` brackets). Part I glossary items use `\glossaryentry{...}` (run-in bold titles).
