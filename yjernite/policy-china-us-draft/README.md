---
title: "China's AI Policies: Overview and US Comparisons"
short_desc: 'An overview of Chinese AI regulatory developments with US comparisons'
emoji: 🌏
colorFrom: red
colorTo: yellow
sdk: docker
pinned: false
header: mini
app_port: 8080
tags:
  - research-article-template
  - ai-policy
  - china
  - us-comparison
---
<div align="center">

# Research Article Template

**A modern, interactive template for scientific writing that brings papers to life.**

Interactive diagrams, math, citations, dark mode, PDF export - all with minimal setup.

**[Live demo & docs](https://huggingface.co/spaces/tfrere/research-article-template)** | [![License: CC BY 4.0](https://img.shields.io/badge/License-CC%20BY%204.0-lightgrey.svg)](https://creativecommons.org/licenses/by/4.0/) [![Hugging Face Spaces](https://img.shields.io/badge/%F0%9F%A4%97%20Hugging%20Face-Spaces-blue)](https://huggingface.co/spaces/tfrere/research-article-template)

</div>

## Quick start

```bash
npx create-research-article my-paper
```

The CLI walks you through setup interactively:
- **Project name** and basic metadata (title, authors, affiliations)
- **Template choice**: `article` (full layout with banner, TOC, citations, figure numbering, PDF export) or `paper` (lighter centered single-column layout)
- **Hugging Face deployment** (optional, auto-creates a Space if `huggingface-cli` is installed)

Then start writing:

```bash
cd my-paper/app
npm run dev              # dev server at localhost:4321
```

## This article

Content source of truth:

| File | Purpose |
|------|---------|
| `markdown/abstract.md` | Abstract (web hero + LaTeX PDF) |
| `markdown/us_china.md` | Report body (use `[@citekey]` citations) |
| `markdown/references.bib` | Bibliography entries |

Sync into the Astro app before dev/build:

```bash
cd app
npm run content:sync   # markdown → app/src/content/chapters/us-china/*.mdx
npm run dev            # http://localhost:4321
npm run build          # production build (also runs sync via prebuild)
npm run preview        # http://localhost:8080
```

The Docker build runs `npm run content:sync` automatically (requires `markdown/` in the repo).

## Deploy to Hugging Face

This project is a **cloned Hugging Face Space** — `origin` already points at the live Space:

```bash
git remote -v
# origin  https://huggingface.co/spaces/yjernite/policy-china-us-draft
```

**Live Space:** https://huggingface.co/spaces/yjernite/policy-china-us-draft

### Push updates

Commit your changes, then push to `origin`:

```bash
git add -A
git commit -m "feat: describe your changes"
git push origin main
```

The Space rebuilds automatically from the root `Dockerfile` (typically 3–5 minutes). PDF/LaTeX export is **disabled** in the Docker build for reliability; the site builds Astro only. Watch progress on the Space page under the **Factory** tab; the site is live when status shows **Running**.

### Local dev before pushing

Requires **Node ≥ 22.12** (Astro 6). From the repo root:

```bash
cd app
git lfs pull          # template assets (if images are missing)
npm install
npm run dev           # http://localhost:4321
```

The Docker build runs `npm run content:sync` from `markdown/` — you do not need to sync manually before pushing.

### If the page looks stale after a successful build

HF caches static assets aggressively. Hard-refresh or append `?v=1` to the URL. If nothing changed, trigger a rebuild:

```bash
git commit --allow-empty -m "chore: trigger Space rebuild"
git push origin main
```

### Keep the gallery tag

Do **not** remove `research-article-template` from the `tags` list in this README’s YAML frontmatter — it powers the [Research Article Gallery](https://huggingface.co/spaces/tfrere/research-article-gallery).

## Template variants

Set `template` in `app/src/content/article.mdx` frontmatter:

| Value | Layout | Best for |
|-------|--------|----------|
| `article` (default) | Banner, sidebar TOC, figure numbering, citation block, PDF export | Full research articles |
| `paper` | Centered single column, no figure numbering, minimal footer | Blog posts, lighter papers |

### External links (paper template)

The `paper` template supports external link buttons below the authors:

```yaml
links:
  - label: "Paper"
    url: "https://arxiv.org/abs/..."
  - label: "Code"
    url: "https://github.com/..."
  - label: "Demo"
    url: "https://huggingface.co/spaces/..."
```

### Title line breaks

Long titles are automatically balanced across lines. You can also force a line break with `\n`:

```yaml
title: "Why Open-Source LLMs\nAre Reshaping the AI Landscape"
```

Titles longer than 60 characters are automatically downsized for readability.

## Edit your content

| File | What |
|------|------|
| `app/src/content/article.mdx` | Main article (metadata + chapter imports) |
| `app/src/content/chapters/` | Chapters (one .mdx per section) |
| `app/src/content/bibliography.bib` | BibTeX references |
| `app/src/content/embeds/` | D3.js HTML visualizations |
| `app/src/content/assets/image/` | Images |
| `app/src/content/assets/data/` | CSV/JSON data files |

## Commands

| Command | What |
|---------|------|
| `npm run dev` | Dev server |
| `npm run build` | Production build |
| `npm run export:pdf` | Export as PDF |
| `npm run export:latex` | Export LaTeX bundle to `latex/build/` |
| `npm run export:latex:pdf` | Export and compile `latex/build/main.pdf` |
| `npm run export:latex:check` | Verify LaTeX build artifacts are up to date |
| `npm run sync:template` | Pull latest template updates |

## Alternative setup

<details>
<summary>Duplicate on Hugging Face</summary>

1. Visit **[Research Article Template](https://huggingface.co/spaces/tfrere/research-article-template)**, click **"Duplicate this Space"**
2. Clone: `git clone git@hf.co:spaces/<your-username>/<your-space>`
3. `cd <your-space>/app && git lfs pull && npm install && npm run dev`
</details>

<details>
<summary>Clone directly</summary>

```bash
git clone https://github.com/tfrere/research-article-template.git
cd research-article-template/app
git lfs install && git lfs pull
npm install && npm run dev
```
</details>

## License

CC-BY-4.0 - [Distill](https://distill.pub/)-inspired, built with [Astro](https://astro.build/) + MDX + D3.js.

**[Discussions](https://huggingface.co/spaces/tfrere/research-article-template/discussions)** | **[@tfrere](https://huggingface.co/tfrere)**