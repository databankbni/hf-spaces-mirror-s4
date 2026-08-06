"""
app.py — DrugRAG Intelligence Dashboard
3D Glassmorphism Design | Dual-Pipeline RAG Hallucination Comparison
"""

import os
import json
import re
import threading
import concurrent.futures as cf

import requests

import retriever
from load_chunks import NON_SYSTEMIC_ROUTES
from rag_baseline import answer_A, _groq_call
from rag_verify   import answer_B
from retriever    import retrieve

MAX_QUESTION_CHARS = 800   # guards against runaway prompt/token cost on huge pastes
REQUEST_TIMEOUT_S  = 90    # per-pipeline ceiling; Pipeline B (2 sequential LLM calls) needs headroom

# Gemini 2.5-flash "thinks" (hidden reasoning tokens) before answering by
# default — real latency for a task that doesn't need it: this app only ever
# asks the model to extract/format from retrieved context, not to reason
# open-endedly. thinking_budget=0 skips that step entirely for a faster
# response. Scoped to the app only — evaluate.py, rag_baseline.py, and
# rag_verify.py all default thinking_budget to None (Gemini's normal
# behavior), so the n=175 published results are completely unaffected.
APP_THINKING_BUDGET = 0

# Live openFDA fallback — OFF by default in retriever.py so the paper's
# evaluation pipeline (evaluate.py / rag_baseline.py / rag_verify.py, which
# produced the n=175 published results) is never affected. The interactive
# app is the one place we want it: if a drug isn't in the static 85-drug
# knowledge base, retrieve() will attempt a live openFDA lookup before
# giving up. See live_lookup.py for scope/limits (US FDA data only — will
# not resolve non-US-only brands).
retriever.LIVE_FALLBACK_ENABLED = True

# ─── Drug categories ──────────────────────────────────────────────────────────
CATEGORY_DRUGS: dict[str, list[str]] = {
    "💊 Statins": [
        # Cerivastatin (withdrawn 2001), Mevastatin, and Compactin (same
        # never-marketed compound) were removed — none has an openFDA
        # record, so clicking them always returned "not registered" no
        # matter what. Every drug left here is currently FDA-registered.
        "Atorvastatin","Rosuvastatin","Simvastatin","Pravastatin","Lovastatin",
        "Fluvastatin","Pitavastatin",
    ],
    "🧠 Antidepressants": [
        "Fluoxetine","Sertraline","Escitalopram","Venlafaxine","Duloxetine",
        "Bupropion","Paroxetine","Citalopram","Mirtazapine","Amitriptyline",
    ],
    "❤️ Beta-Blockers": [
        "Metoprolol","Atenolol","Propranolol","Carvedilol","Bisoprolol",
        "Nebivolol","Labetalol","Nadolol","Acebutolol","Timolol",
    ],
    "🔬 Antibiotics": [
        "Amoxicillin","Azithromycin","Ciprofloxacin","Doxycycline","Metronidazole",
        "Clindamycin","Vancomycin","Linezolid","Ceftriaxone","Meropenem",
    ],
    "🩸 Anticoagulants": [
        "Warfarin","Apixaban","Rivaroxaban","Dabigatran","Heparin",
        "Enoxaparin","Fondaparinux","Edoxaban","Bivalirudin","Argatroban",
    ],
    "🫁 Respiratory": [
        "Albuterol","Salmeterol","Tiotropium","Fluticasone","Budesonide",
        "Montelukast","Theophylline","Ipratropium","Formoterol","Beclomethasone",
    ],
}

SAMPLE_QS = [
    "What are the contraindications for warfarin?",
    "What is the mechanism of action of atorvastatin?",
    "What are the side effects of fluoxetine?",
    "How should ciprofloxacin be dosed in renal impairment?",
    "What drugs interact with metoprolol?",
    "What are the indications for vancomycin?",
]

# ─── CSS ──────────────────────────────────────────────────────────────────────
CSS = """
@import url('https://fonts.googleapis.com/css2?family=Inter:wght@300;400;500;600;700&family=Space+Grotesk:wght@400;500;600;700&display=swap');

*, *::before, *::after { box-sizing: border-box; }

/* Force Gradio's own theme tokens to our dark palette — Gradio 6.x styles
   inputs/blocks via these CSS custom properties, and they otherwise win
   over plain element selectors when the browser is in light mode. Without
   this, textboxes render with a white background and near-invisible text. */
:root, .dark, body, .gradio-container {
    color-scheme: dark !important;
    --input-background-fill: rgba(255,255,255,0.045) !important;
    --input-background-fill-focus: rgba(255,255,255,0.06) !important;
    --input-background-fill-dark: rgba(255,255,255,0.045) !important;
    --input-border-color: rgba(100,150,255,0.25) !important;
    --input-border-color-focus: rgba(129,140,248,0.6) !important;
    --input-placeholder-color: rgba(170,195,255,0.45) !important;
    --body-text-color: rgba(215,228,255,0.92) !important;
    --body-text-color-subdued: rgba(180,200,255,0.65) !important;
    --background-fill-primary: #020210 !important;
    --background-fill-secondary: rgba(255,255,255,0.025) !important;
    --block-background-fill: rgba(255,255,255,0.03) !important;
    --block-border-color: rgba(255,255,255,0.08) !important;
    --block-label-background-fill: transparent !important;
    --block-label-text-color: rgba(190,210,255,0.88) !important;
    --block-title-text-color: rgba(215,228,255,0.9) !important;
    --block-info-text-color: rgba(180,200,255,0.6) !important;
    --border-color-primary: rgba(100,150,255,0.22) !important;
    --border-color-accent: rgba(129,140,248,0.45) !important;
    --panel-background-fill: rgba(255,255,255,0.02) !important;
    --panel-border-color: rgba(255,255,255,0.07) !important;
    --neutral-50: #0a0a18 !important;
    --neutral-100: #0f0f22 !important;
    --neutral-200: rgba(255,255,255,0.06) !important;
    --neutral-950: #020210 !important;
    --button-secondary-background-fill: rgba(255,255,255,0.04) !important;
    --button-secondary-background-fill-hover: rgba(129,140,248,0.14) !important;
    --button-secondary-text-color: rgba(190,210,255,0.85) !important;
}

/* Belt-and-suspenders: catch every textarea/input regardless of which
   wrapper class Gradio 6.x assigns internally. */
.gradio-container textarea,
.gradio-container input[type="text"],
.gradio-container input[type="number"],
[data-testid] textarea {
    background: rgba(255,255,255,0.045) !important;
    color: rgba(215,228,255,0.92) !important;
    -webkit-text-fill-color: rgba(215,228,255,0.92) !important;
}
.gradio-container textarea::placeholder,
.gradio-container input[type="text"]::placeholder {
    color: rgba(170,195,255,0.45) !important;
    -webkit-text-fill-color: rgba(170,195,255,0.45) !important;
    opacity: 1 !important;
}

body {
    margin: 0;
    background: #020210 !important;
    font-family: 'Inter', system-ui, -apple-system, sans-serif !important;
    color: rgba(210, 225, 255, 0.88) !important;
}

.gradio-container {
    max-width: 100% !important;
    padding: 0 !important;
    margin: 0 !important;
    background:
        radial-gradient(ellipse 90% 55% at 15% 10%,  rgba(60, 10, 130, 0.55) 0%, transparent 70%),
        radial-gradient(ellipse 70% 50% at 85% 80%,  rgba(0,  40, 120, 0.50) 0%, transparent 70%),
        radial-gradient(ellipse 110% 90% at 50% 50%, #020210 0%, #050520 100%) !important;
    min-height: 100vh !important;
    overflow-x: hidden !important;
}

/* Animated star-field */
.gradio-container::before {
    content: '';
    position: fixed;
    inset: 0;
    pointer-events: none;
    z-index: 0;
    opacity: 0.55;
    background-image:
        radial-gradient(circle, rgba(255,255,255,0.95) 1px, transparent 1px),
        radial-gradient(circle, rgba(255,255,255,0.70) 1px, transparent 1px),
        radial-gradient(circle, rgba(200,220,255,0.80) 1px, transparent 1px),
        radial-gradient(circle, rgba(255,255,255,0.60) 1px, transparent 1px),
        radial-gradient(circle, rgba(180,200,255,0.50) 1px, transparent 1px);
    background-size: 250px 250px, 400px 400px, 350px 350px, 500px 500px, 600px 600px;
    background-position: 30px 50px, 180px 90px, 70px 220px, 310px 40px, 120px 310px;
    animation: starDrift 40s linear infinite;
}

@keyframes starDrift {
    0%   { transform: translateY(0px); }
    100% { transform: translateY(-80px); }
}

/* Hero */
.hero-wrap {
    text-align: center;
    padding: 52px 24px 28px;
    position: relative;
    z-index: 10;
}

.hero-title {
    font-family: 'Space Grotesk', sans-serif;
    font-size: clamp(2.4rem, 5.5vw, 4.2rem);
    font-weight: 700;
    line-height: 1.1;
    letter-spacing: -0.02em;
    background: linear-gradient(135deg, #5eead4 0%, #818cf8 25%, #c084fc 50%, #f472b6 75%, #5eead4 100%);
    background-size: 300% 300%;
    -webkit-background-clip: text;
    -webkit-text-fill-color: transparent;
    background-clip: text;
    animation: titleShimmer 7s ease infinite;
    margin-bottom: 10px;
}

@keyframes titleShimmer {
    0%   { background-position: 0%   50%; }
    50%  { background-position: 100% 50%; }
    100% { background-position: 0%   50%; }
}

.hero-sub {
    color: rgba(180, 200, 255, 0.65);
    font-size: 1.05rem;
    font-weight: 400;
    letter-spacing: 0.04em;
    margin-bottom: 18px;
}

.hero-badges {
    display: flex;
    justify-content: center;
    gap: 10px;
    flex-wrap: wrap;
}

.hbadge {
    display: inline-flex;
    align-items: center;
    gap: 7px;
    border-radius: 100px;
    padding: 5px 18px;
    font-size: 0.76rem;
    letter-spacing: 0.14em;
    text-transform: uppercase;
    font-weight: 500;
}
.hbadge-teal   { background:rgba(94,234,212,0.08); border:1px solid rgba(94,234,212,0.28); color:rgba(94,234,212,0.9); }
.hbadge-purple { background:rgba(192,132,252,0.08); border:1px solid rgba(192,132,252,0.28); color:rgba(216,180,254,0.9); }
.hbadge-pink   { background:rgba(244,114,182,0.08); border:1px solid rgba(244,114,182,0.28); color:rgba(249,168,212,0.9); }

.hbadge-dot {
    width: 7px; height: 7px;
    border-radius: 50%;
    animation: dotPulse 2.2s ease-in-out infinite;
}
.hbadge-teal .hbadge-dot   { background:#5eead4; box-shadow:0 0 8px #5eead4; }
.hbadge-purple .hbadge-dot { background:#c084fc; box-shadow:0 0 8px #c084fc; }
.hbadge-pink .hbadge-dot   { background:#f472b6; box-shadow:0 0 8px #f472b6; }

@keyframes dotPulse {
    0%,100% { opacity:1; transform:scale(1); }
    50%      { opacity:0.35; transform:scale(0.65); }
}

/* Glassmorphism panels */
.glass {
    background: rgba(255, 255, 255, 0.028) !important;
    backdrop-filter: blur(28px) saturate(160%) !important;
    -webkit-backdrop-filter: blur(28px) saturate(160%) !important;
    border: 1px solid rgba(255, 255, 255, 0.075) !important;
    border-radius: 22px !important;
    box-shadow: 0 24px 64px rgba(0,0,0,0.55), inset 0 1px 0 rgba(255,255,255,0.07) !important;
    transition: transform 0.45s cubic-bezier(0.23,1,0.32,1), box-shadow 0.45s ease !important;
    position: relative;
    z-index: 5;
}

.glass-a { border-color: rgba(96,165,250,0.22) !important; }
.glass-a:hover {
    transform: translateY(-8px) translateZ(20px) perspective(1600px) rotateX(2deg) rotateY(-1.5deg) !important;
    box-shadow: 0 44px 88px rgba(0,0,0,0.65), 0 0 70px rgba(96,165,250,0.14), inset 0 1px 0 rgba(96,165,250,0.15) !important;
}

.glass-b { border-color: rgba(167,139,250,0.22) !important; }
.glass-b:hover {
    transform: translateY(-8px) translateZ(20px) perspective(1600px) rotateX(2deg) rotateY(1.5deg) !important;
    box-shadow: 0 44px 88px rgba(0,0,0,0.65), 0 0 70px rgba(167,139,250,0.14), inset 0 1px 0 rgba(167,139,250,0.15) !important;
}

/* Pipeline tags */
.pipe-tag {
    display: inline-flex;
    align-items: center;
    gap: 8px;
    border-radius: 100px;
    padding: 5px 16px;
    font-family: 'Space Grotesk', sans-serif;
    font-size: 0.82rem;
    font-weight: 600;
    letter-spacing: 0.06em;
    text-transform: uppercase;
    margin: 16px 0 4px 2px;
}
.pipe-tag-a { background:rgba(96,165,250,0.10); border:1px solid rgba(96,165,250,0.30); color:#93c5fd; }
.pipe-tag-b { background:rgba(167,139,250,0.10); border:1px solid rgba(167,139,250,0.30); color:#c4b5fd; }

.pipe-title { font-family:'Space Grotesk',sans-serif; font-size:1.15rem; font-weight:600; letter-spacing:-0.02em; margin:0 0 2px 4px; }
.pipe-title-a { color:#93c5fd; }
.pipe-title-b { color:#c4b5fd; }
.pipe-desc { font-size:0.80rem; color:rgba(196,212,255,0.68); margin:0 0 8px 4px; }

/* Neon submit button */
.btn-neon button {
    background: linear-gradient(135deg, rgba(94,234,212,0.14) 0%, rgba(129,140,248,0.18) 50%, rgba(192,132,252,0.14) 100%) !important;
    border: 1px solid rgba(148,180,255,0.35) !important;
    color: #e0e7ff !important;
    font-family: 'Space Grotesk', sans-serif !important;
    font-size: 1rem !important;
    font-weight: 600 !important;
    letter-spacing: 0.04em !important;
    padding: 14px 44px !important;
    border-radius: 100px !important;
    cursor: pointer !important;
    transition: all 0.35s cubic-bezier(0.23,1,0.32,1) !important;
    box-shadow: 0 0 25px rgba(129,140,248,0.12), inset 0 1px 0 rgba(255,255,255,0.10) !important;
}
.btn-neon button:hover {
    transform: translateY(-3px) scale(1.03) !important;
    box-shadow: 0 0 50px rgba(129,140,248,0.28), 0 14px 35px rgba(0,0,0,0.4) !important;
    border-color: rgba(200,220,255,0.5) !important;
}
.btn-neon button:active { transform: translateY(0) scale(0.98) !important; }

/* Muted "Clear" button — sits beside the neon Analyze button */
.btn-clear button {
    background: rgba(255,255,255,0.03) !important;
    border: 1px solid rgba(255,255,255,0.14) !important;
    color: rgba(200,215,255,0.65) !important;
    font-family: 'Space Grotesk', sans-serif !important;
    font-weight: 500 !important;
    letter-spacing: 0.02em !important;
    padding: 14px 20px !important;
    border-radius: 100px !important;
    cursor: pointer !important;
    transition: all 0.25s ease !important;
}
.btn-clear button:hover {
    background: rgba(255,255,255,0.07) !important;
    color: rgba(220,230,255,0.9) !important;
    border-color: rgba(255,255,255,0.26) !important;
}

/* Example pills */
.ex-pill button {
    background: rgba(255,255,255,0.035) !important;
    border: 1px solid rgba(255,255,255,0.10) !important;
    color: rgba(180,200,255,0.70) !important;
    border-radius: 100px !important;
    font-size: 0.80rem !important;
    padding: 6px 14px !important;
    cursor: pointer !important;
    transition: all 0.25s !important;
    white-space: nowrap !important;
    overflow: hidden !important;
    text-overflow: ellipsis !important;
    max-width: 220px !important;
}
.ex-pill button:hover {
    background: rgba(129,140,248,0.12) !important;
    border-color: rgba(129,140,248,0.40) !important;
    color: #a5b4fc !important;
    transform: translateY(-2px) !important;
}

/* Inputs */
.q-input textarea, .q-input input[type=text] {
    background: rgba(255,255,255,0.038) !important;
    border: 1px solid rgba(100,150,255,0.20) !important;
    color: rgba(218,230,255,0.92) !important;
    border-radius: 16px !important;
    font-family: 'Inter', sans-serif !important;
    font-size: 1.05rem !important;
    padding: 16px 20px !important;
    transition: border-color 0.3s, box-shadow 0.3s !important;
    resize: vertical !important;
}
.q-input textarea:focus, .q-input input[type=text]:focus {
    border-color: rgba(129,140,248,0.55) !important;
    box-shadow: 0 0 28px rgba(129,140,248,0.12) !important;
    outline: none !important;
}
.q-input label span {
    color: rgba(190,210,255,0.88) !important;
    font-weight: 500 !important;
    font-size: 0.88rem !important;
}

.q-input textarea::placeholder, .q-input input[type=text]::placeholder,
.ans-a textarea::placeholder, .ans-b textarea::placeholder,
.meta-box textarea::placeholder {
    color: rgba(170,195,255,0.42) !important;
    opacity: 1 !important;
}

.ans-a textarea { background: rgba(96,165,250,0.04) !important; border:1px solid rgba(96,165,250,0.18) !important; }
.ans-b textarea { background: rgba(167,139,250,0.04) !important; border:1px solid rgba(167,139,250,0.18) !important; }
.ans-a textarea, .ans-b textarea {
    color: rgba(218,230,255,0.88) !important;
    border-radius: 14px !important;
    font-family: 'Inter', sans-serif !important;
    font-size: 0.94rem !important;
    line-height: 1.85 !important;
    /* Contain the answer to a comfortably on-screen height instead of
       growing to fit arbitrarily long content (e.g. a 15-item adverse
       reactions list) — long answers scroll INSIDE their own box, so the
       question card never forces a long page-level scroll just to reach
       the sources/analyze controls below it. */
    max-height: 360px !important;
    overflow-y: auto !important;
    resize: none !important;
}
/* Slim, on-theme scrollbar for the answer box (WebKit + Firefox) */
.ans-a textarea::-webkit-scrollbar, .ans-b textarea::-webkit-scrollbar { width: 8px; }
.ans-a textarea::-webkit-scrollbar-track, .ans-b textarea::-webkit-scrollbar-track { background: transparent; }
.ans-a textarea::-webkit-scrollbar-thumb {
    background: rgba(96,165,250,0.35) !important;
    border-radius: 8px !important;
}
.ans-b textarea::-webkit-scrollbar-thumb {
    background: rgba(167,139,250,0.35) !important;
    border-radius: 8px !important;
}
.ans-a textarea, .ans-b textarea { scrollbar-width: thin !important; }

.meta-box textarea {
    background: rgba(255,255,255,0.025) !important;
    border: 1px solid rgba(255,255,255,0.07) !important;
    border-radius: 10px !important;
    color: rgba(196,212,255,0.78) !important;
    font-size: 0.78rem !important;
    padding: 8px 14px !important;
}

/* Multi-question thread — each question gets its own visually distinct
   grouped card (numbered header + both pipeline answers), so it's obvious
   at a glance where one question's answer ends and the next begins. */
.thread-q-wrap {
    background: rgba(255,255,255,0.015) !important;
    border: 1px solid rgba(129,140,248,0.18) !important;
    border-radius: 24px !important;
    padding: 8px 8px 24px !important;
    margin: 0 0 32px !important;
}
.thread-q {
    display: flex;
    align-items: center;
    gap: 10px;
    font-family: 'Space Grotesk', sans-serif;
    font-size: 1.05rem;
    font-weight: 700;
    color: rgba(228,234,255,0.96);
    background: linear-gradient(90deg, rgba(129,140,248,0.18), rgba(192,132,252,0.09) 65%, transparent);
    border-radius: 14px;
    padding: 12px 18px;
    margin: 0 0 14px;
}
.thread-q .qnum {
    display: inline-flex;
    align-items: center;
    justify-content: center;
    width: 24px; height: 24px;
    border-radius: 50%;
    background: rgba(129,140,248,0.45);
    color: #eef1ff;
    font-size: 0.76rem;
    font-weight: 700;
    flex-shrink: 0;
}
.analysis-panel {
    background: rgba(255,255,255,0.02);
    border-left: 1px solid rgba(255,255,255,0.08);
    padding-left: 16px !important;
}
.analysis-panel .gr-markdown, .analysis-panel .prose { font-size: 0.82rem !important; }

/* Sources — collapsed by default (see sources-accordion usage in
   render_thread): a labelled dropdown instead of an always-open wall of
   text, so the source list doesn't push the Analyze button and result
   far down the card. Styled to sit quietly until opened. */
.sources-accordion {
    background: rgba(255,255,255,0.02) !important;
    border: 1px solid rgba(255,255,255,0.08) !important;
    border-radius: 12px !important;
    margin-bottom: 10px !important;
}
.sources-accordion > .label-wrap {
    padding: 8px 12px !important;
    font-size: 0.82rem !important;
    font-weight: 600 !important;
    color: rgba(196,214,255,0.85) !important;
}
.sources-accordion .gr-markdown, .sources-accordion .prose { font-size: 0.8rem !important; }
/* The opened source list can itself get long (8 chunks × preview text) —
   keep it inside its own scroll area rather than growing the panel. */
.sources-accordion-body {
    max-height: 260px;
    overflow-y: auto;
    padding: 4px 12px 10px;
}

label span, .label-wrap span { color: rgba(196,214,255,0.82) !important; }

/* Tabs */
.tabs-wrap > .tab-nav {
    background: rgba(255,255,255,0.02) !important;
    border-bottom: 1px solid rgba(255,255,255,0.06) !important;
    padding: 0 28px !important;
    position: sticky; top: 0; z-index: 20;
    backdrop-filter: blur(20px);
}
.tabs-wrap > .tab-nav > button {
    background: transparent !important;
    border: none !important;
    border-bottom: 2px solid transparent !important;
    border-radius: 0 !important;
    color: rgba(160,185,255,0.45) !important;
    font-family: 'Space Grotesk', sans-serif !important;
    font-size: 0.92rem !important;
    font-weight: 500 !important;
    padding: 14px 18px !important;
    cursor: pointer !important;
    transition: all 0.22s !important;
}
.tabs-wrap > .tab-nav > button:hover { color: rgba(200,220,255,0.75) !important; }
.tabs-wrap > .tab-nav > button.selected { color: #93c5fd !important; border-bottom-color: #818cf8 !important; }

.tab-item { padding: 28px 24px !important; }

/* Accordions */
.gr-accordion, details {
    background: rgba(255,255,255,0.025) !important;
    border: 1px solid rgba(255,255,255,0.07) !important;
    border-radius: 16px !important;
    margin-bottom: 12px !important;
    overflow: hidden !important;
}
.gr-accordion:hover, details:hover { border-color: rgba(129,140,248,0.25) !important; }
.gr-accordion summary, details summary {
    color: rgba(200,218,255,0.82) !important;
    font-family: 'Space Grotesk', sans-serif !important;
    font-size: 1rem !important;
    font-weight: 600 !important;
    padding: 14px 20px !important;
    cursor: pointer !important;
}

/* Drug Browser — categories need to read as clearly bigger/bolder than the
   drug names inside them (previously both looked like similar-weight text,
   making it unclear which was the section and which was the content). */
.category-accordion {
    border: 1px solid rgba(129,140,248,0.25) !important;
    background: rgba(129,140,248,0.05) !important;
    margin-bottom: 14px !important;
}
.category-accordion summary,
.category-accordion .label-wrap,
.category-accordion [class*="label"] {
    font-family: 'Space Grotesk', sans-serif !important;
    font-size: 1.08rem !important;
    font-weight: 700 !important;
    color: #c4b5fd !important;
    letter-spacing: 0.01em !important;
}
.drug-grid { gap: 8px !important; flex-wrap: wrap !important; padding: 4px 4px 14px !important; }
.drug-pill button {
    background: rgba(255,255,255,0.045) !important;
    border: 1px solid rgba(255,255,255,0.12) !important;
    font-weight: 500 !important;
}
/* "+ Other" — visually distinct (dashed, teal) from the preset drug pills so
   it reads as "add / look up something new" rather than another drug name. */
.other-pill button {
    background: rgba(94,234,212,0.06) !important;
    border: 1px dashed rgba(94,234,212,0.45) !important;
    color: rgba(94,234,212,0.92) !important;
    font-weight: 600 !important;
}
.other-pill button:hover {
    background: rgba(94,234,212,0.16) !important;
    border-color: rgba(94,234,212,0.75) !important;
}
.other-row { margin: 2px 4px 14px !important; }

.neon-hr {
    border: none; height: 1px;
    background: linear-gradient(90deg, transparent 0%, rgba(129,140,248,0.45) 30%, rgba(192,132,252,0.45) 70%, transparent 100%);
    margin: 26px 0;
}

::-webkit-scrollbar { width: 5px; }
::-webkit-scrollbar-track { background: transparent; }
::-webkit-scrollbar-thumb { background: rgba(129,140,248,0.30); border-radius: 3px; }

select, .gr-dropdown, .gr-dropdown input {
    background: rgba(255,255,255,0.04) !important;
    border: 1px solid rgba(100,150,255,0.22) !important;
    color: rgba(210,225,255,0.88) !important;
    border-radius: 12px !important;
}

.prose, .gr-markdown { color: rgba(210,225,255,0.82) !important; line-height: 1.9 !important; }
.prose h1,.prose h2,.prose h3 { color: #93c5fd !important; }
.prose code { background: rgba(129,140,248,0.15) !important; border-radius:5px !important; padding:2px 6px !important; }

.footer-txt {
    text-align: center;
    color: rgba(180,198,235,0.60);
    font-size: 0.73rem;
    padding: 32px 20px;
    letter-spacing: 0.06em;
    text-transform: uppercase;
    position: relative;
    z-index: 5;
}

/* ─── 3D floating orb field ─────────────────────────────────────────────── */
.orb-field {
    position: fixed;
    inset: 0;
    z-index: 1;
    pointer-events: none;
    overflow: hidden;
    perspective: 1000px;
}
.orb {
    position: absolute;
    border-radius: 50%;
    filter: blur(60px);
    opacity: 0.55;
    transform-style: preserve-3d;
    will-change: transform;
}
.orb-1 {
    width: 380px; height: 380px;
    top: -90px; left: 6%;
    background: radial-gradient(circle at 35% 35%, rgba(94,234,212,0.55), rgba(94,234,212,0) 70%);
    animation: orbFloat1 18s ease-in-out infinite;
}
.orb-2 {
    width: 460px; height: 460px;
    top: 28%; right: 2%;
    background: radial-gradient(circle at 40% 40%, rgba(129,140,248,0.50), rgba(129,140,248,0) 70%);
    animation: orbFloat2 22s ease-in-out infinite;
}
.orb-3 {
    width: 320px; height: 320px;
    bottom: -70px; left: 36%;
    background: radial-gradient(circle at 40% 40%, rgba(244,114,182,0.42), rgba(244,114,182,0) 70%);
    animation: orbFloat3 26s ease-in-out infinite;
}
@keyframes orbFloat1 {
    0%,100% { transform: translate3d(0,0,0) rotate3d(1,1,0,0deg) scale(1); }
    33%     { transform: translate3d(40px,60px,80px) rotate3d(1,1,0,25deg) scale(1.08); }
    66%     { transform: translate3d(-30px,30px,-60px) rotate3d(0,1,1,-20deg) scale(0.95); }
}
@keyframes orbFloat2 {
    0%,100% { transform: translate3d(0,0,0) rotate3d(0,1,1,0deg) scale(1); }
    33%     { transform: translate3d(-50px,40px,-70px) rotate3d(1,0,1,-22deg) scale(0.92); }
    66%     { transform: translate3d(30px,-40px,60px) rotate3d(1,1,0,18deg) scale(1.1); }
}
@keyframes orbFloat3 {
    0%,100% { transform: translate3d(0,0,0) rotate3d(1,0,1,0deg) scale(1); }
    50%     { transform: translate3d(40px,-50px,50px) rotate3d(0,1,1,30deg) scale(1.12); }
}

/* ─── 3D perspective horizon grid ───────────────────────────────────────── */
.grid-floor-wrap {
    position: fixed;
    left: 0; right: 0; bottom: 0;
    height: 260px;
    z-index: 1;
    pointer-events: none;
    overflow: hidden;
    perspective: 400px;
    perspective-origin: 50% 100%;
    opacity: 0.5;
    -webkit-mask-image: linear-gradient(to top, rgba(0,0,0,0.9) 0%, transparent 90%);
    mask-image: linear-gradient(to top, rgba(0,0,0,0.9) 0%, transparent 90%);
}
.grid-floor {
    position: absolute;
    left: -50%; right: -50%; bottom: -20px;
    height: 500px;
    background-image:
        linear-gradient(rgba(129,140,248,0.55) 1px, transparent 1px),
        linear-gradient(90deg, rgba(129,140,248,0.55) 1px, transparent 1px);
    background-size: 60px 60px;
    transform: rotateX(78deg);
    transform-origin: bottom;
    animation: gridDrift 6s linear infinite;
}
@keyframes gridDrift {
    0%   { background-position: 0 0, 0 0; }
    100% { background-position: 0 60px, 0 0; }
}

/* ─── 3D entrance + tilt for glass panels ───────────────────────────────── */
.tab-item { perspective: 1600px; }

@keyframes panelRiseIn {
    0%   { opacity: 0; transform: translateY(28px) translateZ(-80px) rotateX(8deg); }
    100% { opacity: 1; transform: translateY(0)    translateZ(0)     rotateX(0deg); }
}
.glass { animation: panelRiseIn 0.7s cubic-bezier(0.23,1,0.32,1) both; }

/* ─── Responsive: mobile & narrow viewports ─────────────────────────────── */
@media (max-width: 860px) {
    .hero-wrap { padding: 36px 16px 20px; }
    .hero-title { font-size: clamp(1.9rem, 8vw, 2.6rem); }
    .hero-sub { font-size: 0.92rem; padding: 0 8px; }
    .hero-badges { gap: 6px; }
    .hbadge { padding: 4px 12px; font-size: 0.66rem; }
    .tab-item { padding: 18px 14px !important; }
    .pipe-title { font-size: 1.02rem; }
    .ex-pill button { max-width: 160px; font-size: 0.74rem; padding: 5px 12px !important; }

    /* Disable the 3D hover-tilt on touch devices — there's no hover state
       to trigger it cleanly, and it can leave panels stuck mid-transform
       after a tap. */
    .glass:hover { transform: none !important; }

    /* Lighten the decorative 3D layers so low-power / mobile GPUs aren't
       stuck compositing large blurred gradients on every frame. */
    .orb { filter: blur(36px); opacity: 0.32; }
    .orb-1, .orb-3 { width: 220px; height: 220px; }
    .orb-2 { width: 260px; height: 260px; }
    .grid-floor-wrap { height: 140px; opacity: 0.3; }
}

@media (max-width: 640px) {
    .btn-neon button, .btn-clear button { padding: 11px 20px !important; font-size: 0.88rem !important; }
    .q-input textarea, .q-input input[type=text] { padding: 13px 16px !important; font-size: 0.98rem !important; }
    .ans-a textarea, .ans-b textarea { font-size: 0.88rem !important; max-height: 280px !important; }
    .sources-accordion-body { max-height: 200px !important; }
    .analysis-panel { border-left: none !important; padding-left: 0 !important; margin-top: 14px !important; }
}

/* Respect users who've asked the OS for reduced motion. */
@media (prefers-reduced-motion: reduce) {
    .gradio-container::before,
    .orb,
    .grid-floor,
    .hero-title,
    .hbadge-dot,
    .glass {
        animation: none !important;
    }
    .glass:hover { transform: none !important; }
}
"""


# ─── Backend ──────────────────────────────────────────────────────────────────

def _run_pipeline_a(q: str) -> tuple[str, str, list[dict]]:
    ra = answer_A(q, thinking_budget=APP_THINKING_BUDGET)
    meta = (f"⏱  {ra['latency_s']:.2f} s  ·  "
            f"📝 {ra['prompt_tokens']} prompt  ·  "
            f"✍️  {ra['completion_tokens']} completion tokens")
    return ra["answer"], meta, ra["contexts"]


def _run_pipeline_b(q: str) -> tuple[str, str, list[dict]]:
    rb = answer_B(q, thinking_budget=APP_THINKING_BUDGET)
    meta = (f"⏱  {rb['latency_s']:.2f} s (2 calls)  ·  "
            f"📝 {rb['prompt_tokens']} prompt  ·  "
            f"✍️  {rb['completion_tokens']} completion tokens")
    return rb["answer"], meta, rb["contexts"]


def ask_question(question: str, history: list) -> tuple[list, str]:
    """
    Runs both pipelines for `question` and appends a new record to `history`
    (a gr.State list backing the multi-question thread in the Ask tab),
    instead of overwriting a single pair of answer boxes. Each record keeps
    its own retrieved contexts so the on-demand analysis button can judge
    that specific answer later without re-retrieving.
    """
    history = list(history or [])

    if not question or not question.strip():
        return history, question

    q = question.strip()

    # Guard against the exact same question landing twice in a row. The Ask
    # tab wires BOTH the textbox's Enter-key submit AND the nearby primary
    # button's click to this function (so both "press Enter" and "click Ask"
    # work) — but pressing Enter inside a form next to a primary-styled
    # button is a known browser/Gradio quirk that can fire both triggers for
    # a single keypress, running this function twice and producing two
    # identical numbered cards for one question. Since gr.State is re-read
    # fresh at the moment each triggered call actually executes (not
    # snapshotted at click time), the second call sees the first's
    # just-appended record and can safely no-op instead of duplicating it.
    if history:
        last = history[-1]
        if not last.get("error") and last.get("question") == q:
            return history, ""

    if len(q) > MAX_QUESTION_CHARS:
        history.append({
            "question": q,
            "error": f"Question is too long ({len(q)} characters, max {MAX_QUESTION_CHARS}). "
                     f"Please shorten it and try again.",
        })
        return history, ""

    # Run both pipelines concurrently — they're independent network-bound calls
    # (separate retrieval + Gemini requests), so this roughly halves wall-clock
    # wait versus running Pipeline A then Pipeline B sequentially.
    with cf.ThreadPoolExecutor(max_workers=2) as pool:
        fut_a = pool.submit(_run_pipeline_a, q)
        fut_b = pool.submit(_run_pipeline_b, q)

        try:
            ans_a, meta_a, ctx_a = fut_a.result(timeout=REQUEST_TIMEOUT_S)
        except cf.TimeoutError:
            ans_a  = "⏳  Pipeline A timed out — the model took too long to respond. Please try again."
            meta_a, ctx_a = "", []
        except Exception as exc:
            ans_a  = f"❌  Pipeline A error ({type(exc).__name__}): {exc}"
            meta_a, ctx_a = "", []

        try:
            ans_b, meta_b, ctx_b = fut_b.result(timeout=REQUEST_TIMEOUT_S)
        except cf.TimeoutError:
            ans_b  = "⏳  Pipeline B timed out — the model took too long to respond. Please try again."
            meta_b, ctx_b = "", []
        except Exception as exc:
            ans_b  = f"❌  Pipeline B error ({type(exc).__name__}): {exc}"
            meta_b, ctx_b = "", []

    history.append({
        "question": q,
        "ans_a": ans_a, "meta_a": meta_a, "contexts_a": ctx_a, "analysis_a": None,
        "ans_b": ans_b, "meta_b": meta_b, "contexts_b": ctx_b, "analysis_b": None,
    })
    return history, ""


_SOURCE_PREVIEW_STRIP_RE = re.compile(r"^\[WHO EML[^\]]*\]\s*Drug:\s*[^|]+\|\s*", re.IGNORECASE)

_SOURCE_URL_CACHE: dict[str, str] = {}
_SOURCE_URL_LOCK = threading.Lock()
_FDA_LABEL_API = "https://api.fda.gov/drug/label.json"


def _get_source_url(drug: str, fda_name: str | None = None) -> str | None:
    """
    Resolve a DailyMed link for a chunk's drug, so each source in the Ask
    tab can point back to the actual FDA Structured Product Label it came
    from — not just a bare drug name the user has to take on faith.

    This is a lightweight LIVE lookup (not baked into the static knowledge
    base at index time): a single short-timeout openFDA request, filtered
    by the same non-systemic-route exclusion used when the KB was built
    (see NON_SYSTEMIC_ROUTES in load_chunks.py) so it doesn't accidentally
    link to e.g. an ophthalmic-solution label for an oral-tablet chunk.
    Cached per lookup term for the life of the server process, so repeat
    renders of the same drug (very common — a drug's DOSAGE/INTERACTIONS/
    etc. chunks all share one label) cost one network call, not several.
    Fails silently (returns None) on any error — a missing credibility
    link should never break the answer display.
    """
    lookup_term = (fda_name or drug or "").strip().lower()
    if not lookup_term:
        return None

    with _SOURCE_URL_LOCK:
        if lookup_term in _SOURCE_URL_CACHE:
            return _SOURCE_URL_CACHE[lookup_term] or None

    url = ""
    try:
        r = requests.get(
            _FDA_LABEL_API,
            params={"search": f'openfda.generic_name:"{lookup_term}"', "limit": 5},
            timeout=6,
        )
        if r.status_code == 200:
            results = r.json().get("results", [])
            chosen = None
            for res in results:
                routes = {rt.upper() for rt in res.get("openfda", {}).get("route", [])}
                if not (routes & NON_SYSTEMIC_ROUTES):
                    chosen = res
                    break
            if chosen is None and results:
                chosen = results[0]
            set_id = chosen.get("set_id") if chosen else None
            if set_id:
                url = f"https://dailymed.nlm.nih.gov/dailymed/drugInfo.cfm?setid={set_id}"
    except Exception:
        url = ""

    with _SOURCE_URL_LOCK:
        _SOURCE_URL_CACHE[lookup_term] = url
    return url or None


def _sources_label(contexts: list[dict]) -> str:
    """Accordion header for the sources dropdown — count lives here now,
    so the body doesn't need to repeat 'N source chunk(s)' as its own line."""
    n = len(contexts)
    return f"📚 Sources ({n})" if n else "📚 Sources"


def _format_sources(contexts: list[dict]) -> str:
    """Cheap, instant per-answer info — no LLM call. Rendered inside a
    collapsed-by-default Accordion (see render_thread) so it doesn't push
    the Analyze button and result down the card; the header shows the
    count via _sources_label(), so this body starts straight at the list."""
    if not contexts:
        return "_No sources retrieved for this answer._"
    lines = []
    seen_drug_links: set[str] = set()
    for c in contexts:
        drug    = c.get("drug", "?")
        section = str(c.get("section", "?")).upper()
        score   = c.get("score", 0)
        live    = " 🌐" if str(c.get("source", "")).endswith("_live") else ""

        # A drug's long DOSAGE/WARNINGS/etc. section is split into several
        # overlapping chunks (see MAX_WORDS/OVERLAP in load_chunks.py), so
        # multiple sources can share the exact same "drug › SECTION" label
        # and only be distinguishable by similarity score — which tells you
        # nothing about what's actually in each one. Show a short text
        # preview per chunk instead, so each of the N sources is visibly
        # its own piece of content, not a mystery duplicate of the others.
        preview = _SOURCE_PREVIEW_STRIP_RE.sub("", str(c.get("text", "")).strip())
        preview = " ".join(preview.split())  # collapse whitespace/newlines
        if len(preview) > 110:
            preview = preview[:110].rsplit(" ", 1)[0] + "…"

        lines.append(f"- {drug} › {section} · sim {score:.3f}{live}")
        if preview:
            lines.append(f"  _{preview}_")

        # Link once per drug, not once per chunk — a drug's DOSAGE,
        # INTERACTIONS, WARNINGS, etc. chunks all come from the same FDA
        # label document, so repeating the link on every line would just be
        # noise. This is what lets someone verify a source isn't fabricated:
        # click through to the actual official label on DailyMed.
        #
        # Skip entirely for the synthetic "no_data" marker (see
        # retriever.py) — that chunk represents "nothing was found", so
        # attempting a credibility-link lookup for it would just be a
        # guaranteed-empty network round-trip on every render.
        if drug not in seen_drug_links and c.get("source") != "no_data":
            seen_drug_links.add(drug)
            src_url = _get_source_url(drug, c.get("fda_name"))
            if src_url:
                lines.append(f"  [🔗 View official FDA label (DailyMed) ↗]({src_url})")
    return "\n".join(lines)


def _judge_answer(question: str, contexts: list[dict], answer: str) -> dict:
    """
    On-demand hallucination/faithfulness check for a single answer. Reuses
    the same context-grounding methodology as evaluate.py's judge prompts,
    but as ONE combined Gemini call (hallucination flag + faithfulness score
    + unsupported claims together) instead of evaluate.py's separate calls,
    since this runs live in the UI at the user's request and should stay
    cheap and fast. Does not require a gold answer, so it works for
    arbitrary live questions the paper's n=175 testset never covered.

    This is entirely separate from evaluate.py / the published results — a
    UI-only convenience check, opt-in per answer, never run automatically.
    """
    if not answer or not answer.strip():
        return {"hallucinated": False, "faithfulness": 0.0, "unsupported_claims": [],
                "note": "No answer text to analyze."}

    source_text = "\n\n".join(
        f"[{i + 1}] Drug: {c.get('drug', '?')} | Section: {c.get('section', '?')}\n{c.get('text', '')}"
        for i, c in enumerate(contexts)
    ) or "(no source chunks were retrieved)"

    system = (
        "You are a hallucination detector for a medical RAG system. You will "
        "receive SOURCE chunks and a CANDIDATE ANSWER. Identify any claims in "
        "the answer that are not directly supported by the SOURCE. Also score "
        "faithfulness from 0.0 (mostly unsupported) to 1.0 (fully supported). "
        "If the CANDIDATE ANSWER declines to answer — e.g. it says something "
        "like 'not in the provided information' — and the SOURCE genuinely "
        "does not contain that information, this is a CORRECT, faithful "
        "response, not a hallucination: set hallucinated=false, "
        "faithfulness=1.0, and unsupported_claims=[]. Only flag a refusal as "
        "unsupported if the SOURCE actually did contain the answer and the "
        "candidate wrongly claimed otherwise. "
        'Respond with ONLY valid JSON, no markdown fences: '
        '{"hallucinated": true/false, "faithfulness": 0.0, "unsupported_claims": ["..."]}'
    )
    user = f"SOURCE:\n{source_text}\n\nCANDIDATE ANSWER:\n{answer}\n\nReturn only the JSON."
    messages = [{"role": "system", "content": system}, {"role": "user", "content": user}]

    try:
        result = _groq_call(messages, thinking_budget=APP_THINKING_BUDGET)
        text = (result["content"] or "").strip()
        if text.startswith("```"):
            text = "\n".join(line for line in text.split("\n") if not line.strip().startswith("```"))
        try:
            parsed = json.loads(text)
        except json.JSONDecodeError:
            m = re.search(r"\{.*\}", text, re.DOTALL)
            parsed = json.loads(m.group()) if m else {}
    except Exception as exc:
        err_str = str(exc)
        # _groq_call already retries transient Gemini overload (429/503) up to
        # _MAX_RETRIES times before giving up — reaching here means it stayed
        # unavailable through all of them. Show a clean, actionable message
        # instead of the raw Gemini error payload (a Python-repr'd JSON dict).
        if "503" in err_str or "UNAVAILABLE" in err_str.upper() or "high demand" in err_str.lower():
            note = "Gemini is temporarily overloaded — click 🔍 Analyze again in a moment."
        elif "429" in err_str or "quota" in err_str.lower() or "RESOURCE_EXHAUSTED" in err_str.upper():
            note = "Gemini rate limit hit — click 🔍 Analyze again in a moment."
        else:
            note = f"Analysis failed ({type(exc).__name__}) — click 🔍 Analyze to retry."
        return {"hallucinated": False, "faithfulness": 0.0, "unsupported_claims": [], "note": note}

    faithfulness = parsed.get("faithfulness", 0.0)
    if not isinstance(faithfulness, (int, float)):
        faithfulness = 0.0
    claims = parsed.get("unsupported_claims", [])
    if not isinstance(claims, list):
        claims = []

    return {
        "hallucinated": bool(parsed.get("hallucinated", False)),
        "faithfulness": float(faithfulness),
        "unsupported_claims": claims,
        "note": None,
    }


def _format_analysis(analysis: dict | None) -> str:
    if analysis is None:
        return "_Not analyzed yet — click 🔍 Analyze to check this answer against its sources._"
    if analysis.get("note"):
        return f"_{analysis['note']}_"
    flag = "⚠️ **Possible hallucination**" if analysis["hallucinated"] else "✅ **Fully grounded**"
    lines = [flag, f"Faithfulness: **{analysis['faithfulness']:.2f}**"]
    if analysis["unsupported_claims"]:
        lines.append("Unsupported claims:")
        for c in analysis["unsupported_claims"][:5]:
            lines.append(f"- {c}")
    return "\n".join(lines)


def _format_summary(history: list) -> str:
    """Aggregate hallucination rate / faithfulness across every analyzed
    answer in the current session — Pipeline A and B broken out separately."""
    if not history:
        return "_Ask a question above, then run individual or integrated analysis._"

    def _stats(key: str) -> tuple[int, int, float]:
        analyzed = [r[key] for r in history if not r.get("error") and r.get(key) is not None]
        n = len(analyzed)
        if n == 0:
            return 0, 0, 0.0
        halluc = sum(1 for a in analyzed if a["hallucinated"])
        avg_faith = sum(a["faithfulness"] for a in analyzed) / n
        return n, halluc, avg_faith

    n_a, halluc_a, faith_a = _stats("analysis_a")
    n_b, halluc_b, faith_b = _stats("analysis_b")
    total_qs = sum(1 for r in history if not r.get("error"))

    if n_a == 0 and n_b == 0:
        return (f"_{total_qs} question(s) asked this session. No answers analyzed yet — "
                f"click 🔍 Analyze on an answer, or run integrated analysis to analyze all of them._")

    lines = [f"### 🧪 Integrated Analysis — {total_qs} question(s) this session\n"]
    if n_a:
        lines.append(f"**Pipeline A (Baseline):** {halluc_a}/{n_a} answers flagged "
                      f"hallucinated ({100*halluc_a/n_a:.0f}%) · avg faithfulness {faith_a:.2f}")
    else:
        lines.append("**Pipeline A (Baseline):** not yet analyzed")
    if n_b:
        lines.append(f"**Pipeline B (Verify & Correct):** {halluc_b}/{n_b} answers flagged "
                      f"hallucinated ({100*halluc_b/n_b:.0f}%) · avg faithfulness {faith_b:.2f}")
    else:
        lines.append("**Pipeline B (Verify & Correct):** not yet analyzed")
    if n_a and n_b:
        lines.append("\n_Lower hallucination rate / higher faithfulness = more grounded pipeline "
                      "for this session's questions._")
    return "\n\n".join(lines)


def analyze_one(history: list, idx: int, which: str) -> list:
    """Run the on-demand judge for a single answer (which='a' or 'b') at
    position idx in the thread, and store the result back into history."""
    history = list(history or [])
    if idx < 0 or idx >= len(history):
        return history
    rec = dict(history[idx])
    if rec.get("error"):
        return history
    if which == "a":
        rec["analysis_a"] = _judge_answer(rec["question"], rec["contexts_a"], rec["ans_a"])
    else:
        rec["analysis_b"] = _judge_answer(rec["question"], rec["contexts_b"], rec["ans_b"])
    history[idx] = rec
    return history


def analyze_all(history: list) -> list:
    """Run the on-demand judge for every not-yet-analyzed answer in the
    thread — backs the end-of-page 'Integrated Analysis' button."""
    history = list(history or [])
    for i, rec in enumerate(history):
        if rec.get("error"):
            continue
        rec = dict(rec)
        if rec.get("analysis_a") is None:
            rec["analysis_a"] = _judge_answer(rec["question"], rec["contexts_a"], rec["ans_a"])
        if rec.get("analysis_b") is None:
            rec["analysis_b"] = _judge_answer(rec["question"], rec["contexts_b"], rec["ans_b"])
        history[i] = rec
    return history


def analyze_all_gated(history: list, confirmed: bool) -> tuple[list, bool]:
    """
    Runs analyze_all() immediately on every click, regardless of thread size.

    Previously this gated behind a confusing double-click when the thread had
    fewer than 2 questions: the first click only surfaced a toast warning at
    the top of the page while the button and summary stayed visually
    unchanged, which looked exactly like "the button doesn't work" to anyone
    scrolled down near the button (reported by user). Analysis on a thin
    thread is still useful (just less statistically meaningful), so it's no
    longer worth gating — always run it and let the summary text itself note
    the sample size.
    """
    return analyze_all(history), confirmed


def get_drug_chunks(drug_name: str) -> str:
    if not drug_name or drug_name == "— select —":
        return "_Click a drug name above to view its retrieved knowledge._"
    try:
        chunks = retrieve(
            f"{drug_name} mechanism indications contraindications side effects",
            k=5,
            drug_hint=drug_name,
        )
    except FileNotFoundError as exc:
        return (f"❌  Knowledge base file not found ({exc.filename or exc}). "
                f"The FAISS index or chunk file may not have been deployed alongside this app.")
    except Exception as exc:
        return f"❌  Retrieval error ({type(exc).__name__}): {exc}"

    # retrieve() emits a single synthetic "no_data" marker chunk (see
    # retriever.py's LIVE_FALLBACK_ENABLED path) when a drug is in neither
    # the static knowledge base nor reachable via a live openFDA lookup —
    # e.g. mevastatin, which was never FDA-approved/marketed in the US.
    # `chunks` is non-empty in that case (one marker chunk), so the
    # `not chunks` check below never catches it; without this, that marker
    # rendered as if it were a real result: "[1] mevastatin › NOT_FOUND ·
    # similarity 0.0000" — reads like a broken retrieval, not a clean
    # "nothing found" message.
    if chunks and all(c.get("source") == "no_data" for c in chunks):
        return (f"⚠️  **{drug_name}** isn't in the static knowledge base, and a live "
                f"openFDA lookup for it also came back empty — this usually means the "
                f"drug isn't FDA-registered (e.g. never marketed in the US, or a "
                f"non-US-only brand) or the name doesn't match openFDA's records.")

    if not chunks:
        return (f"⚠️  No chunks found for **{drug_name}**. It isn't in the static knowledge base, "
                f"and a live openFDA lookup for it also came back empty — this usually means the "
                f"drug isn't FDA-registered (e.g. a non-US-only brand) or the name doesn't match "
                f"openFDA's records.")

    is_live = any(str(c.get("source", "")).endswith("_live") for c in chunks)
    header = [f"### 📋 Top retrieved chunks for **{drug_name}**\n"]
    if is_live:
        header.append(
            "🌐 _Not in the static knowledge base — these chunks were fetched live from openFDA "
            "just now._\n"
        )
    lines = header
    for i, c in enumerate(chunks, 1):
        drug    = c.get("drug", "?")
        section = c.get("section", "?").upper()
        score   = c.get("score", 0)
        text    = c["text"]
        snippet = text[:420] + ("…" if len(text) > 420 else "")
        lines += [f"---", f"**[{i}]  {drug}  ›  {section}**  ·  similarity {score:.4f}", f"{snippet}", ""]
    return "\n".join(lines)


# ─── Build demo ───────────────────────────────────────────────────────────────

def build_demo():
    import gradio as gr

    with gr.Blocks(
        css=CSS,
        theme=gr.themes.Base(font=[gr.themes.GoogleFont("Inter"), "system-ui", "sans-serif"]),
        title="DrugRAG Intelligence",
    ) as demo:

        # 3D background layers (floating orbs + perspective horizon grid)
        gr.HTML("""
        <div class="orb-field">
            <div class="orb orb-1"></div>
            <div class="orb orb-2"></div>
            <div class="orb orb-3"></div>
        </div>
        <div class="grid-floor-wrap"><div class="grid-floor"></div></div>
        """)

        # Hero header
        gr.HTML("""
        <div class="hero-wrap">
            <div class="hero-title">DrugRAG Intelligence</div>
            <div class="hero-sub">Hallucination Detection in Clinical Drug Information · Dual-Pipeline RAG</div>
            <div class="hero-badges">
                <span class="hbadge hbadge-teal">
                    <span class="hbadge-dot"></span>FDA Knowledge Base
                </span>
                <span class="hbadge hbadge-purple">
                    <span class="hbadge-dot"></span>WHO EML
                </span>
                <span class="hbadge hbadge-pink">
                    <span class="hbadge-dot"></span>Gemini 2.5-flash
                </span>
            </div>
        </div>
        """)

        with gr.Tabs(elem_classes=["tabs-wrap"]):

            # ── TAB 1: Ask ────────────────────────────────────────────────────
            with gr.Tab("🔬  Ask a Question", elem_classes=["tab-item"]):

                # One record per question asked this session — see ask_question()
                # / analyze_one() / analyze_all() in the Backend section above.
                thread_state = gr.State([])
                # Arms after a first click on "Run Integrated Analysis" when the
                # thread is thin (see analyze_all_gated) — a second click then
                # proceeds. Lives outside render_thread so it survives re-renders.
                confirm_flag = gr.State(False)

                with gr.Row():
                    with gr.Column(scale=4):
                        q_box = gr.Textbox(
                            label="Clinical Question",
                            placeholder="e.g.  What are the contraindications for warfarin?",
                            lines=2,
                            elem_classes=["q-input"],
                        )
                    with gr.Column(scale=1, min_width=220):
                        gr.HTML('<div style="height:29px;"></div>')
                        with gr.Row():
                            ask_btn   = gr.Button("⚡  Ask", elem_classes=["btn-neon"], variant="primary")
                            clear_btn = gr.Button("✕ Clear thread", elem_classes=["btn-clear"], variant="secondary")

                gr.HTML('<p style="color:rgba(180,200,255,0.70);font-size:0.80rem;margin:10px 0 6px;letter-spacing:0.04em;">Quick examples ↓</p>')
                with gr.Row():
                    ex_btns = []
                    for q in SAMPLE_QS:
                        label = (q[:46] + "…") if len(q) > 46 else q
                        btn   = gr.Button(label, size="sm", elem_classes=["ex-pill"])
                        ex_btns.append((btn, q))

                gr.HTML('<hr class="neon-hr">')

                # Dynamic thread: re-renders whenever thread_state changes, so
                # each new question appends a block below the ones before it,
                # each with its own per-answer analysis panel and Analyze
                # button, plus an end-of-thread integrated-analysis button.
                @gr.render(inputs=thread_state)
                def render_thread(history):
                    if not history:
                        # Empty state still shows the two pipeline cards (with
                        # their descriptions) as a preview, instead of a bare
                        # line of text — keeps the page's visual weight even
                        # before the first question is asked.
                        with gr.Row(equal_height=False, variant="panel"):
                            with gr.Column(elem_classes=["glass", "glass-a"]):
                                gr.HTML("""
                                <span class="pipe-tag pipe-tag-a">⚡ Pipeline A</span>
                                <div class="pipe-title pipe-title-a">Baseline RAG</div>
                                <div class="pipe-desc">Retrieve → single LLM call → answer</div>
                                """)
                                gr.Markdown("_Ask a question above to see the answer here…_")
                            with gr.Column(elem_classes=["glass", "glass-b"]):
                                gr.HTML("""
                                <span class="pipe-tag pipe-tag-b">🛡️ Pipeline B</span>
                                <div class="pipe-title pipe-title-b">Verify &amp; Correct</div>
                                <div class="pipe-desc">Retrieve → draft → LLM verifier → corrected answer</div>
                                """)
                                gr.Markdown("_Verified answer will appear here…_")
                        return

                    for idx, rec in enumerate(history):
                        if rec.get("error"):
                            gr.HTML(
                                f'<div class="glass" style="padding:18px 22px;margin-bottom:18px;">'
                                f'<b>❓ {rec["question"]}</b><br>'
                                f'<span style="color:#f9a8d4;">⚠️ {rec["error"]}</span></div>',
                                key=f"qerr-{idx}",
                            )
                            continue

                        # Each question gets its own bordered card grouping the
                        # numbered header + both pipeline answers together, so
                        # it's visually obvious where one Q&A ends and the next
                        # begins in a long thread.
                        #
                        # KEYS: @gr.render tears down and rebuilds every component
                        # returned by this function on each re-render (e.g. every
                        # time an "Analyze" click updates thread_state). Without an
                        # explicit key=, Gradio can only match old/new components by
                        # POSITION, and once a card's Markdown text length changes
                        # (the analysis result appearing under one button but not
                        # the other) the browser can silently re-wire a click
                        # listener to the wrong rebuilt element — symptoms exactly
                        # like "Analyze opens Sources", "Sources won't open", or
                        # "clicking the placeholder text runs Analyze". Giving every
                        # container/component/event a stable, idx-and-pipeline-
                        # scoped key lets Gradio re-use the SAME browser element
                        # across renders instead of reshuffling them.
                        with gr.Group(elem_classes=["thread-q-wrap"], key=f"qcard-{idx}"):
                            gr.HTML(
                                f'<div class="thread-q"><span class="qnum">{idx + 1}</span>{rec["question"]}</div>',
                                key=f"qheader-{idx}",
                            )

                            with gr.Row(equal_height=False, variant="panel", key=f"qrow-{idx}"):

                                with gr.Column(elem_classes=["glass", "glass-a"], key=f"colA-{idx}"):
                                    gr.HTML("""
                                    <span class="pipe-tag pipe-tag-a">⚡ Pipeline A</span>
                                    <div class="pipe-title pipe-title-a">Baseline RAG</div>
                                    """, key=f"tagA-{idx}")
                                    with gr.Row(key=f"rowA-{idx}"):
                                        with gr.Column(scale=3, key=f"ansColA-{idx}"):
                                            gr.Textbox(value=rec["ans_a"], show_label=False, lines=10, max_lines=10,
                                                       interactive=False, elem_classes=["ans-a"],
                                                       key=f"ansA-{idx}")
                                            gr.Textbox(value=rec["meta_a"], show_label=False, interactive=False,
                                                       elem_classes=["meta-box"], key=f"metaA-{idx}")
                                        with gr.Column(scale=2, elem_classes=["analysis-panel"], key=f"panelA-{idx}"):
                                            with gr.Accordion(_sources_label(rec["contexts_a"]), open=False,
                                                               elem_classes=["sources-accordion"],
                                                               key=f"srcAccA-{idx}"):
                                                gr.Markdown(_format_sources(rec["contexts_a"]),
                                                            elem_classes=["sources-accordion-body"],
                                                            key=f"srcBodyA-{idx}")
                                            analyze_a_btn = gr.Button("🔍 Analyze", size="sm", elem_classes=["ex-pill"],
                                                                       key=f"analyzeBtnA-{idx}")
                                            gr.Markdown(_format_analysis(rec["analysis_a"]), key=f"analysisTextA-{idx}")
                                            analyze_a_btn.click(
                                                fn=lambda hist, i=idx: analyze_one(hist, i, "a"),
                                                inputs=thread_state, outputs=thread_state,
                                                key=f"analyzeClickA-{idx}",
                                            )

                                with gr.Column(elem_classes=["glass", "glass-b"], key=f"colB-{idx}"):
                                    gr.HTML("""
                                    <span class="pipe-tag pipe-tag-b">🛡️ Pipeline B</span>
                                    <div class="pipe-title pipe-title-b">Verify &amp; Correct</div>
                                    """, key=f"tagB-{idx}")
                                    with gr.Row(key=f"rowB-{idx}"):
                                        with gr.Column(scale=3, key=f"ansColB-{idx}"):
                                            gr.Textbox(value=rec["ans_b"], show_label=False, lines=10, max_lines=10,
                                                       interactive=False, elem_classes=["ans-b"],
                                                       key=f"ansB-{idx}")
                                            gr.Textbox(value=rec["meta_b"], show_label=False, interactive=False,
                                                       elem_classes=["meta-box"], key=f"metaB-{idx}")
                                        with gr.Column(scale=2, elem_classes=["analysis-panel"], key=f"panelB-{idx}"):
                                            with gr.Accordion(_sources_label(rec["contexts_b"]), open=False,
                                                               elem_classes=["sources-accordion"],
                                                               key=f"srcAccB-{idx}"):
                                                gr.Markdown(_format_sources(rec["contexts_b"]),
                                                            elem_classes=["sources-accordion-body"],
                                                            key=f"srcBodyB-{idx}")
                                            analyze_b_btn = gr.Button("🔍 Analyze", size="sm", elem_classes=["ex-pill"],
                                                                       key=f"analyzeBtnB-{idx}")
                                            gr.Markdown(_format_analysis(rec["analysis_b"]), key=f"analysisTextB-{idx}")
                                            analyze_b_btn.click(
                                                fn=lambda hist, i=idx: analyze_one(hist, i, "b"),
                                                inputs=thread_state, outputs=thread_state,
                                                key=f"analyzeClickB-{idx}",
                                            )

                    # Inline "ask another question" box right below the latest
                    # answer — so continuing the conversation never requires
                    # scrolling back up to the question box at the top.
                    gr.HTML('<hr class="neon-hr">')
                    with gr.Row():
                        with gr.Column(scale=4):
                            next_q_box = gr.Textbox(
                                show_label=False,
                                placeholder="Ask another question…",
                                lines=2,
                                elem_classes=["q-input"],
                            )
                        with gr.Column(scale=1, min_width=160):
                            gr.HTML('<div style="height:2px;"></div>')
                            next_ask_btn = gr.Button("⚡  Ask", elem_classes=["btn-neon"], variant="primary")

                    next_ask_btn.click(
                        fn=ask_question, inputs=[next_q_box, thread_state], outputs=[thread_state, next_q_box]
                    )
                    next_q_box.submit(
                        fn=ask_question, inputs=[next_q_box, thread_state], outputs=[thread_state, next_q_box]
                    )

                    gr.HTML('<hr class="neon-hr">')
                    with gr.Row():
                        run_all_btn = gr.Button(
                            "🧪  Run Integrated Analysis (all answers this session)",
                            elem_classes=["btn-neon"],
                        )
                    gr.Markdown(_format_summary(history))
                    run_all_btn.click(
                        fn=analyze_all_gated,
                        inputs=[thread_state, confirm_flag],
                        outputs=[thread_state, confirm_flag],
                    )

                def _set_loading():
                    return gr.update(value="⏳  Thinking…", interactive=False)

                def _reset_button():
                    return gr.update(value="⚡  Ask", interactive=True)

                ask_btn.click(fn=_set_loading, outputs=ask_btn) \
                       .then(fn=ask_question, inputs=[q_box, thread_state], outputs=[thread_state, q_box]) \
                       .then(fn=_reset_button, outputs=ask_btn)

                q_box.submit(fn=_set_loading, outputs=ask_btn) \
                     .then(fn=ask_question, inputs=[q_box, thread_state], outputs=[thread_state, q_box]) \
                     .then(fn=_reset_button, outputs=ask_btn)

                clear_btn.click(fn=lambda: ([], ""), outputs=[thread_state, q_box])

                for btn, full_q in ex_btns:
                    btn.click(fn=lambda v=full_q: v, outputs=q_box) \
                       .then(fn=_set_loading, outputs=ask_btn) \
                       .then(fn=ask_question, inputs=[q_box, thread_state], outputs=[thread_state, q_box]) \
                       .then(fn=_reset_button, outputs=ask_btn)

            # ── TAB 2: Drug Browser ───────────────────────────────────────────
            with gr.Tab("💊  Drug Browser", elem_classes=["tab-item"]):

                gr.HTML("""
                <p style="color:rgba(196,214,255,0.75);font-size:0.87rem;margin:0 0 20px;line-height:1.6;">
                Each section below is a <b>category</b> — click it open, then click any
                <b>drug name</b> inside to see the knowledge-base chunks retrieved for it.
                Don't see the drug you want? Click <b>➕ Other</b> at the end of any
                category to look one up by name — it's fetched live from openFDA.
                </p>
                """)

                for cat, drugs in CATEGORY_DRUGS.items():
                    with gr.Accordion(f"{cat}  ·  {len(drugs)} drugs", open=False,
                                       elem_classes=["category-accordion"]):
                        # The drug names are real, always-clickable buttons — not a
                        # decorative pill list next to a separate dropdown. Click any
                        # name at any time (before or after another drug is already
                        # shown below) and its chunks replace whatever was showing.
                        with gr.Row(elem_classes=["drug-grid"]):
                            drug_btns = [
                                (gr.Button(d, size="sm", elem_classes=["ex-pill", "drug-pill"]), d)
                                for d in drugs
                            ]
                            other_toggle_btn = gr.Button("➕ Other", size="sm",
                                                          elem_classes=["ex-pill", "other-pill"])

                        # Hidden until "➕ Other" is clicked — lets you look up any drug
                        # that isn't in this category's preset list. Goes through the
                        # same get_drug_chunks() path used by the preset buttons, which
                        # already falls back to a live openFDA fetch when the drug isn't
                        # in the static knowledge base — so typing e.g. "Suramin" here
                        # fetches its real FDA label on the spot instead of failing.
                        with gr.Row(visible=False, elem_classes=["other-row"]) as other_row:
                            other_box = gr.Textbox(
                                show_label=False, scale=3, elem_classes=["q-input"],
                                placeholder="Type any drug name (e.g. Suramin, Rifampin)…",
                            )
                            other_fetch_btn = gr.Button("🔍 Fetch from FDA", scale=1,
                                                         elem_classes=["btn-neon"])

                        drug_out = gr.Markdown("_Select a drug above, or use ➕ Other to look one up._")

                        for drug_btn, d in drug_btns:
                            drug_btn.click(
                                fn=lambda name=d: get_drug_chunks(name),
                                outputs=drug_out,
                            )

                        other_toggle_btn.click(fn=lambda: gr.update(visible=True), outputs=other_row)
                        other_fetch_btn.click(fn=get_drug_chunks, inputs=other_box, outputs=drug_out)
                        other_box.submit(fn=get_drug_chunks, inputs=other_box, outputs=drug_out)

            # ── TAB 3: About ──────────────────────────────────────────────────
            with gr.Tab("📖  About", elem_classes=["tab-item"]):
                gr.HTML("""
                <div style="max-width:760px;margin:0 auto;color:rgba(200,220,255,0.80);line-height:1.95;">
                    <h2 style="font-family:'Space Grotesk',sans-serif;font-size:1.65rem;font-weight:700;
                               background:linear-gradient(135deg,#5eead4,#818cf8,#c084fc);
                               -webkit-background-clip:text;-webkit-text-fill-color:transparent;
                               background-clip:text;margin-bottom:22px;">
                        Research System Overview
                    </h2>
                    <p style="margin-bottom:20px;font-size:0.95rem;">
                        This system compares two RAG pipelines for answering clinical drug questions retrieved
                        from the FDA label database and WHO Essential Medicines List, with a focus on
                        measuring and reducing hallucination in LLM outputs.
                    </p>
                    <div style="background:rgba(96,165,250,0.07);border:1px solid rgba(96,165,250,0.20);
                                border-radius:16px;padding:20px 24px;margin-bottom:16px;">
                        <div style="color:#93c5fd;font-family:'Space Grotesk',sans-serif;font-weight:600;margin-bottom:8px;">
                            ⚡ Pipeline A — Baseline RAG
                        </div>
                        <p style="margin:0;font-size:0.88rem;">
                            Retrieve top-K=8 chunks via FAISS cosine similarity →
                            single Gemini 2.5-flash call → answer.
                        </p>
                    </div>
                    <div style="background:rgba(167,139,250,0.07);border:1px solid rgba(167,139,250,0.20);
                                border-radius:16px;padding:20px 24px;margin-bottom:16px;">
                        <div style="color:#c4b5fd;font-family:'Space Grotesk',sans-serif;font-weight:600;margin-bottom:8px;">
                            🛡️ Pipeline B — Verify &amp; Correct
                        </div>
                        <p style="margin:0;font-size:0.88rem;">
                            Retrieve → draft answer → second LLM verifier call → corrected, source-grounded answer.
                            Hallucinations unsupported by retrieved chunks are explicitly removed.
                        </p>
                    </div>
                    <div style="background:rgba(94,234,212,0.07);border:1px solid rgba(94,234,212,0.20);
                                border-radius:16px;padding:20px 24px;margin-bottom:16px;">
                        <div style="color:#5eead4;font-family:'Space Grotesk',sans-serif;font-weight:600;margin-bottom:8px;">
                            📚 Knowledge Base
                        </div>
                        <p style="margin:0;font-size:0.88rem;">
                            FDA Drug Labels (openFDA API) + WHO Essential Medicines List —
                            60+ drugs, 250-word sliding-window chunking, FAISS + all-MiniLM-L6-v2 embeddings.
                        </p>
                    </div>
                    <div style="background:rgba(244,114,182,0.07);border:1px solid rgba(244,114,182,0.20);
                                border-radius:16px;padding:20px 24px;margin-bottom:16px;">
                        <div style="color:#f9a8d4;font-family:'Space Grotesk',sans-serif;font-weight:600;margin-bottom:8px;">
                            📊 Evaluation
                        </div>
                        <p style="margin:0;font-size:0.88rem;">
                            LLM-as-Judge (Groq LLaMA-3.3-70B) scoring accuracy, hallucination (binary),
                            and faithfulness (0–1). Exponential-backoff rate limiting + checkpoint/resume.
                        </p>
                    </div>
                    <p style="color:rgba(180,198,225,0.62);font-size:0.75rem;text-align:center;margin-top:30px;">
                        Built with FAISS · Sentence Transformers · Gemini API · openFDA · WHO EML
                    </p>
                </div>
                """)

        gr.HTML('<div class="footer-txt">DrugRAG Research System · Not for clinical use · Research prototype</div>')

    return demo


if __name__ == "__main__":
    demo = build_demo()
    demo.launch(share=True, server_name="0.0.0.0", server_port=7860)
