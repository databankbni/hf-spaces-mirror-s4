import os
import re
import json
import random
import gradio as gr
from neo4j import GraphDatabase
from groq import Groq
from dotenv import load_dotenv

load_dotenv()

NEO4J_URI = os.environ["NEO4J_URI"]
NEO4J_USER = os.environ["NEO4J_USER"]
NEO4J_PASSWORD = os.environ["NEO4J_PASSWORD"]
GROQ_API_KEY = os.environ["GROQ_API_KEY"]

print("Booting MediGraph — connecting to Neo4j driver (lazy, no queries yet)...", flush=True)

driver = GraphDatabase.driver(
    NEO4J_URI,
    auth=(NEO4J_USER, NEO4J_PASSWORD),
    max_connection_lifetime=200,
    connection_acquisition_timeout=15,
    connection_timeout=10,
)
groq_client = Groq(api_key=GROQ_API_KEY)
GROQ_MODEL = "llama-3.3-70b-versatile"

GRAPH_SCHEMA = """
Nodes:
  (:Patient {patient_id: string, name: string, age: integer, gender: string, blood_type: string})
  (:Disease {name: string})
  (:Medicine {name: string})
  (:Doctor {name: string})
  (:Hospital {name: string})
  (:InsuranceProvider {name: string})
Relationships:
  (:Patient)-[:HAS_CONDITION]->(:Disease)    e.g. Bobby Jackson HAS_CONDITION Cancer
  (:Patient)-[:PRESCRIBED]->(:Medicine)      e.g. Bobby Jackson PRESCRIBED Paracetamol
     (this relationship has properties: date_of_admission, discharge_date,
      admission_type, billing_amount (float), room_number (integer), test_results)
  (:Patient)-[:TREATED_BY]->(:Doctor)
  (:Patient)-[:ADMITTED_TO]->(:Hospital)
  (:Patient)-[:INSURED_BY]->(:InsuranceProvider)
"""


def ask_llm(prompt, max_tokens=500):
    response = groq_client.chat.completions.create(
        model=GROQ_MODEL,
        max_tokens=max_tokens,
        messages=[{"role": "user", "content": prompt}],
    )
    return response.choices[0].message.content


def question_to_cypher(question):
    prompt = f"""You translate questions into Neo4j Cypher queries.
Graph schema:
{GRAPH_SCHEMA}
Rules:
- Only use the node labels, relationship types, and properties above.
- Return ONLY the Cypher query, nothing else -- no explanation, no markdown fences.
- Always include a RETURN clause.
- ALWAYS match names case-insensitively, e.g. use
  `WHERE toLower(m.name) = toLower("paracetamol")` or
  `WHERE toLower(s.name) CONTAINS toLower("fever")`
  instead of an exact-match property map like {{name: "fever"}}.
  Never assume the user typed the exact casing stored in the database.
- Patient, doctor, hospital, disease, and medicine names may be phrased
  slightly differently than the question (e.g. spacing/case variants). If the question uses a general term,
  prefer `CONTAINS` over exact match so it catches related variants. Only use
  exact match (`=`) if the question already names a specific, exact term.
- Output EXACTLY ONE Cypher statement. Never emit two statements separated
  by a semicolon (e.g. "MATCH ... RETURN ...; MATCH ... RETURN ..."), even
  if the question has multiple parts. Combine multi-part questions into a
  single query using multiple MATCH/OPTIONAL MATCH clauses feeding into one
  final RETURN, e.g.:
    MATCH (p:Patient)-[:HAS_CONDITION]->(d:Disease)
    WHERE toLower(d.name) = toLower("cancer")
    OPTIONAL MATCH (p)-[:PRESCRIBED]->(m:Medicine)
    OPTIONAL MATCH (p)-[:TREATED_BY]->(doc:Doctor)
    RETURN p.name AS patient,
           collect(DISTINCT m.name) AS medications,
           collect(DISTINCT doc.name) AS doctors
  A trailing semicolon at the very end of the single statement is fine;
  a semicolon followed by another MATCH/RETURN is not.
- Avoid UNION for multi-part questions. UNION requires every sub-query to
  return identically-named columns, which is easy to get wrong and causes
  a syntax error. Instead, use OPTIONAL MATCH clauses (as shown above) that
  all feed into one final RETURN with clearly distinct column names.
- Patient names may be typed in any case/spacing; always use
  toLower(p.name) CONTAINS toLower("...") for patient name lookups.
- Numeric properties (age, billing_amount, room_number) should be compared
  with numeric operators (>, <, =), not string CONTAINS.
- When a question asks about "patients with X" where X is a disease, use
  (:Patient)-[:HAS_CONDITION]->(:Disease).
- Whenever a relationship's properties are needed in the RETURN or WHERE
  clause (e.g. billing_amount, test_results on PRESCRIBED), you MUST bind
  a variable to that relationship in the MATCH pattern, e.g.
  -[pr:PRESCRIBED]-> , never a bare -[:PRESCRIBED]-> . Never reference a
  relationship variable that wasn't declared in the MATCH clause -- this
  causes a syntax error.
Question: {question}
Cypher query:"""
    cypher = ask_llm(prompt, max_tokens=200).strip()
    cypher = re.sub(r"^```(cypher)?|```$", "", cypher, flags=re.MULTILINE).strip()
    # Defensive fallback: if the model still emits two statements separated
    # by a semicolon (e.g. "...RETURN x; MATCH ... RETURN y"), keep only the
    # first statement so the driver doesn't choke on the second one.
    if ";" in cypher.rstrip(";"):
        cypher = cypher.split(";")[0].strip()
    return cypher


def run_cypher(cypher):
    with driver.session() as session:
        result = session.run(cypher)
        records = [record.data() for record in result]
    return records


def results_to_answer(question, cypher, records):
    prompt = f"""A user asked: "{question}"
We ran this Cypher query against a medical graph database:
{cypher}
It returned this raw data:
{json.dumps(records, indent=2)[:3000]}
Write a short, clear, friendly answer to the user's question based ONLY on this data.
If the data is empty, say so plainly rather than guessing.
Do not invent medical information beyond what's in the data."""
    return ask_llm(prompt, max_tokens=400)


def get_graph_stats():
    try:
        with driver.session() as session:
            pat_count = session.run("MATCH (p:Patient) RETURN count(p) AS c").single()["c"]
            dis_count = session.run("MATCH (d:Disease) RETURN count(d) AS c").single()["c"]
            med_count = session.run("MATCH (m:Medicine) RETURN count(m) AS c").single()["c"]
            doc_count = session.run("MATCH (doc:Doctor) RETURN count(doc) AS c").single()["c"]
            hos_count = session.run("MATCH (h:Hospital) RETURN count(h) AS c").single()["c"]
            edge_count = session.run("MATCH ()-[r]->() RETURN count(r) AS c").single()["c"]
        return pat_count, dis_count, med_count, doc_count, hos_count, edge_count
    except Exception as e:
        print(f"get_graph_stats failed: {e}", flush=True)
        return "—", "—", "—", "—", "—", "—"


LOADING_HTML = """
<div class="loading-card">
    <div class="loading-orbit">
        <span></span><span></span><span></span>
    </div>
    <div class="loading-text">
        <span class="loading-line">translating question &rarr; cypher</span>
        <span class="loading-line">querying graph</span>
        <span class="loading-line">composing answer</span>
    </div>
</div>
"""

HISTORY = []  # in-memory Q&A log for this session, most recent first


def render_history():
    if not HISTORY:
        return "<div class='answer-empty'>No questions asked yet this session.</div>"
    rows = ""
    for i, (q, a) in enumerate(HISTORY[:8]):
        rows += f"""
        <div class="history-item">
            <div class="history-q">Q{len(HISTORY) - i}. {q}</div>
            <div class="history-a">{a}</div>
        </div>
        """
    return rows


def ask_question(question):
    if not question or not question.strip():
        yield (
            "<div class='answer-empty'>Ask something to see an answer here.</div>",
            "",
            gr.update(),
            gr.update(interactive=True, value="Ask MediGraph"),
        )
        return

    # disable the button + show loading state immediately
    yield (
        LOADING_HTML,
        "",
        gr.update(),
        gr.update(interactive=False, value="Thinking…"),
    )

    try:
        is_repeat = any(q.lower() == question.strip().lower() for q, _ in HISTORY)

        cypher = question_to_cypher(question)
        records = run_cypher(cypher)
        answer = results_to_answer(question, cypher, records)

        word_count = len(answer.split())
        reading_time = max(1, round(word_count / 200))
        dupe_html = (
            '<div class="dupe-flag">You asked something like this before</div>'
            if is_repeat else ""
        )

        answer_html = f"""
        <div class="answer-card">
            <div class="answer-mark">01</div>
            <div style="flex:1">
                {dupe_html}
                <div class="answer-text">{answer}</div>
                <div class="answer-meta">{word_count} words · ~{reading_time} min read</div>
            </div>
        </div>
        """

        debug_info = (
            f"Generated Cypher:\n{cypher}\n\n"
            f"Raw results ({len(records)} rows):\n"
            f"{json.dumps(records, indent=2)[:1500]}"
        )

        HISTORY.insert(0, (question.strip(), answer))
        del HISTORY[20:]

        yield (
            answer_html,
            debug_info,
            gr.update(value=render_history()),
            gr.update(interactive=True, value="Ask MediGraph"),
        )
    except Exception as e:
        error_html = f"""
        <div class="answer-card answer-error">
            <div class="answer-mark">!</div>
            <div class="answer-text">Something went wrong: {e}</div>
        </div>
        """
        yield (
            error_html,
            "",
            gr.update(),
            gr.update(interactive=True, value="Ask MediGraph"),
        )


QUESTION_POOL = [
    "How many patients have Cancer?",
    "How many patients have Diabetes?",
    "Which patients have Arthritis?",
    "How many patients have Obesity?",
    "List patients with Hypertension.",
    "How many patients have Asthma?",
    "Which patients were prescribed Paracetamol?",
    "How many patients were prescribed Lipitor?",
    "Which patients were prescribed Penicillin?",
    "What medication was Bobby Jackson prescribed?",
    "How many patients were prescribed Ibuprofen?",
    "Which doctor treated the most patients?",
    "Which hospital admitted the most patients?",
    "How many patients does Matthew Smith treat?",
    "Which patients were admitted to Sons and Miller?",
    "How many patients are insured by Blue Cross?",
    "Which insurance provider covers the most patients?",
    "What is the average billing amount for Cancer patients?",
    "Which patients had an Urgent admission type?",
    "What was Bobby Jackson's test result?",
    "How many patients had an Emergency admission?",
    "What is the highest billing amount recorded?",
    "Which patients have abnormal test results?",
    "How many male patients are there?",
    "How many patients have blood type B-?",
    "What is the average age of patients with Diabetes?",
    "How many patients are over 60?",
    "Which doctors treat patients with Cancer?",
    "What medications were prescribed to patients with Hypertension?",
    "Which hospital has the highest average billing amount?",
    "Do any patients with Diabetes have abnormal test results?",
]


def shuffle_examples():
    picks = random.sample(QUESTION_POOL, 5)
    return [gr.update(value=p) for p in picks]


THEME = gr.themes.Soft(
    primary_hue="teal",
    secondary_hue="orange",
    neutral_hue="stone",
    font=[gr.themes.GoogleFont("Space Grotesk"), "ui-sans-serif", "system-ui", "sans-serif"],
).set(
    body_background_fill="#0b1418",
    body_background_fill_dark="#0b1418",
    block_background_fill="rgba(233, 224, 207, 0.04)",
    block_border_width="1px",
    block_border_color="rgba(233, 224, 207, 0.16)",
    block_radius="4px",
    block_shadow="0 20px 60px rgba(0, 0, 0, 0.5)",
    button_primary_background_fill="linear-gradient(90deg, #c2703d, #e8c27a)",
    button_primary_background_fill_hover="linear-gradient(90deg, #a85c2e, #d4ab5f)",
    button_primary_text_color="#0b1418",
    input_background_fill="rgba(233, 224, 207, 0.05)",
    body_text_color="#e9e0cf",
    block_label_text_color="#c9a877",
    block_title_text_color="#f4ecd8",
)

CUSTOM_CSS = """
@import url('https://fonts.googleapis.com/css2?family=Space+Grotesk:wght@400;500;700&family=JetBrains+Mono:wght@400;500&display=swap');

:root {
    --edge-pad: 64px;
    --bg: #0a1114;
    --line: rgba(233, 224, 207, 0.14);
    --amber: #e8c27a;
    --rust: #c2703d;
    --teal: #2c8c86;
    --mx: 50%;
    --my: 35%;
}

*:focus-visible {
    outline: 2px solid #e8c27a !important;
    outline-offset: 2px !important;
}

.gradio-container {
    position: relative;
    overflow-x: hidden;
    background: var(--bg) !important;
}

/* ================= static, single-color themed backdrop ================= */
/* Flat base color + cheap static grid + static grain texture + a spotlight
   that tracks the cursor via a CSS custom property (updated in JS on
   mousemove, throttled with rAF). Only a background-position/gradient is
   touched per frame -- no filter, no blur, negligible GPU cost. */

.scene {
    position: fixed;
    inset: 0;
    z-index: -1;
    overflow: hidden;
    pointer-events: none;
    background: var(--bg);
}
.scene .glow {
    position: absolute;
    inset: 0;
    background: radial-gradient(ellipse 60% 45% at 50% 30%, rgba(44, 140, 134, 0.10), transparent 60%);
}
.scene .spotlight {
    position: absolute;
    inset: 0;
    background: radial-gradient(circle 380px at var(--mx) var(--my), rgba(232, 194, 122, 0.05), transparent 70%);
}
.scene .grain {
    position: absolute;
    inset: 0;
    opacity: 0.05;
    mix-blend-mode: overlay;
    background-image: url("data:image/svg+xml;utf8,<svg xmlns='http://www.w3.org/2000/svg' width='120' height='120'><filter id='n'><feTurbulence type='fractalNoise' baseFrequency='0.9' numOctaves='2' stitchTiles='stitch'/></filter><rect width='100%25' height='100%25' filter='url(%23n)'/></svg>");
    background-size: 120px 120px;
}
.scene .grid-overlay {
    position: absolute;
    inset: 0;
    background-image:
        linear-gradient(rgba(233, 224, 207, 0.05) 1px, transparent 1px),
        linear-gradient(90deg, rgba(233, 224, 207, 0.05) 1px, transparent 1px);
    background-size: 64px 64px;
    mask-image: radial-gradient(ellipse 90% 70% at 50% 25%, black 25%, transparent 88%);
}
.scene .neuron-tree {
    position: absolute;
    bottom: 8vh;
    right: 10%;
    width: min(26vw, 300px);
    opacity: 0.5;
}

/* ---------- HUD corner brackets: sci-fi accent on key panels ---------- */
.hud { position: relative; }
.hud::before, .hud::after {
    content: "";
    position: absolute;
    width: 14px;
    height: 14px;
    border-color: rgba(232, 194, 122, 0.45);
    pointer-events: none;
}
.hud::before { top: -1px; left: -1px; border-top: 1.5px solid; border-left: 1.5px solid; }
.hud::after { top: -1px; right: -1px; border-top: 1.5px solid; border-right: 1.5px solid; }

/* ---------- editorial index labels + tick dividers ---------- */
.index-tag {
    display: inline-flex;
    align-items: center;
    gap: 8px;
    font-family: 'JetBrains Mono', monospace;
    font-size: 0.68rem;
    letter-spacing: 0.2em;
    color: rgba(233, 224, 207, 0.4);
    text-transform: uppercase;
    margin-bottom: 10px;
}
.index-tag .num { color: var(--amber); }
.tick-rule {
    width: 100%;
    height: 1px;
    background-image: repeating-linear-gradient(
        90deg, rgba(233,224,207,0.22) 0, rgba(233,224,207,0.22) 1px,
        transparent 1px, transparent 8px
    );
    margin: 4px 0 0 0;
}

/* ---------- top bar: brand mark + nav dots ---------- */
.topbar {
    position: fixed;
    top: 0; left: 0; right: 0;
    z-index: 40;
    display: flex;
    align-items: center;
    justify-content: space-between;
    padding: 26px 42px;
    pointer-events: none;
}
.topbar .brand {
    display: flex;
    align-items: center;
    gap: 10px;
    font-family: 'Space Grotesk', sans-serif;
    font-weight: 700;
    letter-spacing: 0.12em;
    color: #f4ecd8;
    font-size: 1rem;
    text-transform: uppercase;
}
.topbar .brand svg { width: 30px; height: 30px; }
.topbar .nav-mono {
    display: flex;
    gap: 22px;
    font-family: 'JetBrains Mono', monospace;
    font-size: 0.68rem;
    letter-spacing: 0.14em;
    text-transform: uppercase;
    color: rgba(233, 224, 207, 0.55);
}
.topbar .nav-mono span::before { content: "◈  "; color: #2c8c86; }

/* ---------- side rail dots ---------- */
.side-rail {
    position: fixed;
    top: 50%;
    transform: translateY(-50%);
    z-index: 30;
    display: flex;
    flex-direction: column;
    align-items: center;
    gap: 14px;
    pointer-events: none;
    opacity: 0.65;
}
.side-rail.left { left: 26px; }
.side-rail.right { right: 26px; }
.side-rail .ring {
    width: 34px; height: 34px;
    border: 1px solid rgba(233,224,207,0.28);
    border-radius: 50%;
    display: flex; align-items: center; justify-content: center;
    font-family: 'JetBrains Mono', monospace;
    color: #e8c27a;
    font-size: 0.75rem;
}
.side-rail .rail-line {
    width: 1px;
    height: 90px;
    background: linear-gradient(180deg, rgba(233,224,207,0.35), transparent);
}

/* ---------- pulse / molecule motif ---------- */
.pulse-motif {
    position: fixed;
    right: 6%;
    top: 50%;
    transform: translateY(-50%);
    width: min(38vw, 460px);
    z-index: 1;
    opacity: 0.5;
    pointer-events: none;
}
.pulse-motif .ecg-line {
    stroke-dasharray: 340;
    stroke-dashoffset: 340;
    animation: drawEcg 4s ease-in-out infinite;
}
@keyframes drawEcg {
    0%   { stroke-dashoffset: 340; opacity: 0.2; }
    45%  { stroke-dashoffset: 0; opacity: 1; }
    70%  { stroke-dashoffset: 0; opacity: 1; }
    100% { stroke-dashoffset: -340; opacity: 0.2; }
}

/* ---------- hero (centered) ---------- */
#title-block {
    text-align: center;
    padding: 150px 24px 10px 24px;
    max-width: 900px;
    margin: 0 auto;
    box-sizing: border-box;
    display: flex;
    flex-direction: column;
    align-items: center;
}
#title-block .eyebrow {
    display: block;
    font-family: 'JetBrains Mono', monospace;
    font-size: 0.72rem;
    letter-spacing: 0.5em;
    color: #7fb8b3;
    text-transform: uppercase;
    margin-bottom: 18px;
}
#title-block h1 {
    font-family: 'Space Grotesk', sans-serif;
    font-size: clamp(2.8rem, 7vw, 5.2rem);
    font-weight: 700;
    letter-spacing: 0.01em;
    line-height: 0.98;
    color: #f4ecd8;
    margin-bottom: 6px;
    text-transform: uppercase;
    text-shadow: 0 0 40px rgba(232, 194, 122, 0.15);
    text-align: center;
}
#title-block h1 span {
    background: linear-gradient(90deg, #c2703d, #e8c27a, #2c8c86);
    -webkit-background-clip: text;
    -webkit-text-fill-color: transparent;
}
#title-block .sub-caps {
    display: block;
    font-family: 'JetBrains Mono', monospace;
    font-size: clamp(0.9rem, 2vw, 1.15rem);
    letter-spacing: 0.55em;
    color: rgba(233, 224, 207, 0.4);
    text-transform: uppercase;
    margin-bottom: 24px;
}
#title-block p {
    font-family: 'JetBrains Mono', monospace;
    color: #c9a877;
    font-size: 0.92rem;
    opacity: 0.85;
    max-width: 560px;
    letter-spacing: 0.02em;
    text-align: center;
    margin: 0 auto;
}

/* ---------- stat row (centered) ---------- */
.stat-row { display: flex; justify-content: center; gap: 1px; margin: 34px auto 0 auto; flex-wrap: wrap; }
.stat-chip {
    background: rgba(233, 224, 207, 0.03);
    border: 1px solid rgba(233, 224, 207, 0.14);
    padding: 16px 32px;
    min-width: 120px;
    text-align: center;
    transition: background 0.25s ease, border-color 0.25s ease, transform 0.25s ease;
}
.stat-chip:hover {
    background: rgba(233, 224, 207, 0.07);
    border-color: rgba(194,112,61,0.5);
    transform: translateY(-3px);
}
.stat-number {
    font-family: 'JetBrains Mono', monospace;
    font-size: 1.6rem;
    font-weight: 600;
    color: #e8c27a;
}
.stat-label {
    font-family: 'JetBrains Mono', monospace;
    font-size: 0.68rem;
    color: #7fb8b3;
    text-transform: uppercase;
    letter-spacing: 0.14em;
    margin-top: 4px;
}

/* ---------- badges (centered) ---------- */
.badge-row { display: flex; justify-content: center; gap: 8px; flex-wrap: wrap; margin: 16px auto 0 auto; }
.badge {
    font-family: 'JetBrains Mono', monospace;
    padding: 5px 12px;
    background: transparent;
    border: 1px solid rgba(233, 224, 207, 0.25);
    color: #c9a877;
    font-size: 0.7rem;
    letter-spacing: 0.08em;
    text-transform: uppercase;
}

#main-content-row {
    padding-left: var(--edge-pad) !important;
    padding-right: var(--edge-pad) !important;
    box-sizing: border-box;
    margin: 10px auto 0 auto;
    max-width: 1280px;
}
.glass-panel {
    background:
        linear-gradient(180deg, rgba(233,224,207,0.045), rgba(233,224,207,0.02)) !important;
    border: 1px solid rgba(233, 224, 207, 0.14) !important;
    border-radius: 4px !important;
    margin-top: 40px;
    box-shadow: inset 0 1px 0 rgba(233,224,207,0.06), 0 24px 60px rgba(0,0,0,0.35);
    padding-top: 6px !important;
}
@media (max-width: 1100px) {
    .pulse-motif { opacity: 0.18; width: 60vw; }
    #main-content-row { padding-left: 24px !important; padding-right: 24px !important; }
    .side-rail { display: none; }
    .hud::before, .hud::after { width: 10px; height: 10px; }
}
@media (max-width: 640px) {
    .index-tag { font-size: 0.6rem; letter-spacing: 0.14em; }
    #title-block { padding-top: 120px; }
}

/* ---------- quick query row ---------- */
.qq-header {
    display: flex;
    align-items: center;
    justify-content: center;
    font-family: 'JetBrains Mono', monospace;
    font-size: 0.72rem;
    letter-spacing: 0.12em;
    text-transform: uppercase;
    color: #7fb8b3;
    margin: 18px 0 8px 0;
}
.qq-row {
    display: grid !important;
    grid-template-columns: repeat(5, 1fr) 44px;
    gap: 10px;
    align-items: stretch;
}
.qq-row > * { min-width: 0 !important; width: 100% !important; }
.qq-btn-wrap {
    min-width: 0;
    height: 100%;
}
#refresh-btn {
    width: 44px !important;
    max-width: 44px !important;
    min-width: 44px !important;
}
#refresh-btn button {
    min-width: 0 !important;
    width: 44px !important;
    height: 100% !important;
    aspect-ratio: 1 / 1;
    padding: 0 !important;
    font-size: 1rem !important;
    background: rgba(233,224,207,0.03) !important;
    border: 1px solid rgba(233,224,207,0.25) !important;
    color: #e8c27a !important;
    border-radius: 999px !important;
}
#refresh-btn button:hover {
    border-color: rgba(194,112,61,0.7) !important;
    transform: rotate(180deg);
    transition: transform 0.4s ease;
}
.qq-btn button {
    display: -webkit-box !important;
    -webkit-line-clamp: 2;
    -webkit-box-orient: vertical;
    overflow: hidden;
    width: 100% !important;
    height: 100% !important;
    min-height: 58px !important;
    font-family: 'JetBrains Mono', monospace !important;
    font-size: 0.76rem !important;
    line-height: 1.35 !important;
    white-space: normal !important;
    text-align: left !important;
    justify-content: center !important;
    align-items: center !important;
    background: rgba(233,224,207,0.02) !important;
    border: 1px solid rgba(233,224,207,0.14) !important;
    color: #e9e0cf !important;
    border-radius: 6px !important;
    padding: 10px 12px !important;
    transition: border-color 0.2s ease, background 0.2s ease, transform 0.2s ease;
}
.qq-btn button:hover {
    border-color: #c2703d !important;
    background: rgba(194,112,61,0.08) !important;
    transform: translateY(-2px);
}
@media (max-width: 900px) {
    .qq-row { grid-template-columns: repeat(2, 1fr) 44px; }
}

/* ---------- recent questions (localStorage) ---------- */
.recent-header {
    font-family: 'JetBrains Mono', monospace;
    font-size: 0.68rem;
    letter-spacing: 0.12em;
    text-transform: uppercase;
    color: #7fb8b3;
    margin: 14px 0 6px 0;
    display: none;
}
.recent-header.visible { display: block; }
#recent-chips {
    display: flex;
    flex-wrap: wrap;
    gap: 8px;
    margin-bottom: 6px;
}
.recent-chip {
    font-family: 'JetBrains Mono', monospace;
    font-size: 0.7rem;
    padding: 5px 12px;
    border: 1px solid rgba(233,224,207,0.2);
    border-radius: 999px;
    color: rgba(233,224,207,0.7);
    background: rgba(233,224,207,0.02);
    cursor: pointer;
    transition: border-color 0.2s ease, color 0.2s ease;
}
.recent-chip:hover { border-color: #2c8c86; color: #e8c27a; }

/* ---------- char counter + shortcut hint ---------- */
.input-meta {
    display: flex;
    justify-content: space-between;
    font-family: 'JetBrains Mono', monospace;
    font-size: 0.66rem;
    color: rgba(233,224,207,0.35);
    margin-top: 4px;
    letter-spacing: 0.04em;
}

/* ---------- ask button ---------- */
#ask-btn button {
    font-family: 'JetBrains Mono', monospace;
    font-weight: 600 !important;
    letter-spacing: 0.05em;
    text-transform: uppercase;
    border-radius: 3px !important;
    transition: opacity 0.2s ease;
}
#ask-btn button:disabled { opacity: 0.6; cursor: progress; }

/* ---------- answer card ---------- */
.answer-card {
    display: flex;
    gap: 18px;
    align-items: flex-start;
    background: rgba(233, 224, 207, 0.03);
    border: 1px solid rgba(233, 224, 207, 0.16);
    border-left: 3px solid #c2703d;
    border-radius: 2px;
    padding: 22px 24px;
    animation: fadein 0.4s ease;
    position: relative;
}
.answer-card.answer-error { border-left-color: #d9534f; }
.answer-mark {
    font-family: 'JetBrains Mono', monospace;
    font-size: 0.85rem;
    color: #c9a877;
    border: 1px solid rgba(233,224,207,0.3);
    border-radius: 999px;
    width: 28px; height: 28px;
    display: flex; align-items: center; justify-content: center;
    flex-shrink: 0;
}
.answer-text { font-size: 1.05rem; line-height: 1.65; color: #f4ecd8; }
/* ---------- rotating empty-state tips ---------- */
.answer-empty {
    font-family: 'JetBrains Mono', monospace;
    text-align: center;
    padding: 34px;
    color: #7fb8b3;
    font-size: 0.95rem;
    opacity: 0.8;
    transition: opacity 0.4s ease;
}
.answer-empty.fading { opacity: 0; }

/* ---------- answer meta line (word count / reading time) ---------- */
.answer-meta {
    font-family: 'JetBrains Mono', monospace;
    font-size: 0.66rem;
    letter-spacing: 0.06em;
    text-transform: uppercase;
    color: rgba(233, 224, 207, 0.35);
    margin-top: 14px;
    padding-top: 10px;
    border-top: 1px solid rgba(233, 224, 207, 0.1);
}

/* ---------- duplicate-question flag ---------- */
.dupe-flag {
    display: inline-block;
    font-family: 'JetBrains Mono', monospace;
    font-size: 0.64rem;
    letter-spacing: 0.06em;
    text-transform: uppercase;
    color: #e8c27a;
    border: 1px solid rgba(232, 194, 122, 0.35);
    border-radius: 3px;
    padding: 3px 8px;
    margin-bottom: 10px;
}
@keyframes fadein {
    from { opacity: 0; transform: translateY(6px); }
    to   { opacity: 1; transform: translateY(0); }
}

/* ---------- history log ---------- */
.history-item {
    padding: 14px 0;
    border-bottom: 1px solid rgba(233,224,207,0.1);
}
.history-item:last-child { border-bottom: none; }
.history-q {
    font-family: 'JetBrains Mono', monospace;
    font-size: 0.78rem;
    color: #e8c27a;
    margin-bottom: 6px;
}
.history-a { font-size: 0.92rem; line-height: 1.55; color: rgba(244,236,216,0.85); }

/* ---------- loading animation ---------- */
.loading-card {
    display: flex;
    align-items: center;
    gap: 22px;
    padding: 30px 24px;
    background: rgba(233, 224, 207, 0.03);
    border: 1px solid rgba(233, 224, 207, 0.16);
    border-left: 3px solid #e8c27a;
    border-radius: 2px;
    animation: fadein 0.3s ease;
}
.loading-orbit {
    position: relative;
    width: 40px;
    height: 40px;
    flex-shrink: 0;
}
.loading-orbit span {
    position: absolute;
    top: 50%; left: 50%;
    width: 8px; height: 8px;
    margin: -4px;
    border-radius: 50%;
    background: #e8c27a;
    animation: orbit 1.2s linear infinite;
}
.loading-orbit span:nth-child(1) { background: #c2703d; animation-delay: 0s; }
.loading-orbit span:nth-child(2) { background: #e8c27a; animation-delay: -0.4s; }
.loading-orbit span:nth-child(3) { background: #2c8c86; animation-delay: -0.8s; }
@keyframes orbit {
    0%   { transform: rotate(0deg) translateX(16px) rotate(0deg); opacity: 0.4; }
    50%  { opacity: 1; }
    100% { transform: rotate(360deg) translateX(16px) rotate(-360deg); opacity: 0.4; }
}
.loading-text { display: flex; flex-direction: column; gap: 6px; }
.loading-line {
    font-family: 'JetBrains Mono', monospace;
    font-size: 0.85rem;
    color: #a7b8b5;
    opacity: 0;
    animation: reveal 3.6s ease-in-out infinite;
}
.loading-line:nth-child(1) { animation-delay: 0s; }
.loading-line:nth-child(2) { animation-delay: 1.2s; }
.loading-line:nth-child(3) { animation-delay: 2.4s; }
@keyframes reveal {
    0%   { opacity: 0; transform: translateX(-4px); }
    10%  { opacity: 1; transform: translateX(0); }
    30%  { opacity: 1; }
    40%  { opacity: 0.25; }
    100% { opacity: 0.25; }
}

/* ---------- inputs ---------- */
textarea, input[type="text"] { border-radius: 3px !important; }
#question-box textarea { font-size: 1.05rem !important; font-family: 'JetBrains Mono', monospace !important; }

/* ---------- footer ---------- */
.footer-row {
    display: flex;
    justify-content: center;
    gap: 26px;
    margin: 50px 0 20px 0;
    font-family: 'JetBrains Mono', monospace;
    font-size: 0.72rem;
    letter-spacing: 0.08em;
    text-transform: uppercase;
    color: rgba(233, 224, 207, 0.4);
}

/* ---------- scrollbar ---------- */
::-webkit-scrollbar { width: 10px; }
::-webkit-scrollbar-track { background: transparent; }
::-webkit-scrollbar-thumb {
    background: linear-gradient(180deg, #c2703d, #2c8c86);
    border-radius: 10px;
}
footer { visibility: hidden; }

/* ---------- bottom live ticker ---------- */
.live-ticker {
    position: fixed;
    left: 0; right: 0; bottom: 0;
    z-index: 50;
    display: flex;
    align-items: center;
    gap: 14px;
    background: rgba(5, 8, 14, 0.9);
    border-top: 1px solid rgba(233, 224, 207, 0.14);
    padding: 9px 20px;
    overflow: hidden;
    font-family: 'JetBrains Mono', monospace;
}
.live-tag {
    flex-shrink: 0;
    font-size: 0.68rem;
    letter-spacing: 0.1em;
    color: #ff8a80;
    animation: livePulse 1.6s ease-in-out infinite;
}
@keyframes livePulse { 0%, 100% { opacity: 1; } 50% { opacity: 0.35; } }
.ticker-track {
    overflow: hidden;
    flex: 1;
    display: flex;
    -webkit-mask-image: linear-gradient(90deg, transparent, black 6%, black 94%, transparent);
    mask-image: linear-gradient(90deg, transparent, black 6%, black 94%, transparent);
}
.ticker-track .ticker-seq {
    display: inline-flex;
    align-items: center;
    gap: 14px;
    white-space: nowrap;
    flex-shrink: 0;
}
.ticker-track {
    animation: tickerScroll 34s linear infinite;
}
@keyframes tickerScroll {
    from { transform: translateX(0); }
    to   { transform: translateX(-50%); }
}
.ticker-item { display: inline-flex; align-items: center; gap: 6px; font-size: 0.7rem; letter-spacing: 0.06em; }
.ticker-label { color: rgba(233, 224, 207, 0.45); text-transform: uppercase; }
.ticker-value { color: #e8c27a; font-weight: 600; }
.ticker-dot { color: rgba(233, 224, 207, 0.2); margin: 0 4px; font-size: 0.55rem; }
body, .gradio-container { padding-bottom: 40px; }

/* ---------- amenities: scroll progress bar ---------- */
#scroll-progress {
    position: fixed;
    top: 0; left: 0;
    height: 3px;
    width: 0%;
    background: linear-gradient(90deg, #c2703d, #e8c27a, #2c8c86);
    z-index: 9999;
    box-shadow: 0 0 8px rgba(232, 194, 122, 0.5);
}

/* ---------- amenities: back to top ---------- */
#back-to-top {
    position: fixed;
    bottom: 46px;
    right: 24px;
    z-index: 60;
    width: 42px;
    height: 42px;
    border-radius: 50%;
    background: rgba(10, 16, 20, 0.85);
    border: 1px solid rgba(233, 224, 207, 0.28);
    color: #e8c27a;
    font-family: 'JetBrains Mono', monospace;
    font-size: 1.1rem;
    display: flex;
    align-items: center;
    justify-content: center;
    cursor: pointer;
    opacity: 0;
    pointer-events: none;
    transform: translateY(8px);
    transition: opacity 0.25s ease, transform 0.25s ease, border-color 0.2s ease;
}
#back-to-top.visible { opacity: 1; pointer-events: auto; transform: translateY(0); }
#back-to-top:hover { border-color: #c2703d; }

/* ---------- focus mode + idle auto-dim ---------- */
/* Both just tween opacity on already-static elements -- no layout thrash,
   no filter, cheap on any machine. */
.side-rail, .pulse-motif, .live-ticker, .topbar .nav-mono {
    transition: opacity 0.6s ease;
}
body.focus-mode .side-rail,
body.focus-mode .pulse-motif,
body.focus-mode .live-ticker,
body.focus-mode .topbar .nav-mono,
body.idle-dim .side-rail,
body.idle-dim .pulse-motif,
body.idle-dim .live-ticker,
body.idle-dim .topbar .nav-mono {
    opacity: 0.06;
    pointer-events: none;
}
#focus-toggle {
    position: fixed;
    top: 26px;
    right: 42px;
    z-index: 45;
    font-family: 'JetBrains Mono', monospace;
    font-size: 0.62rem;
    letter-spacing: 0.1em;
    text-transform: uppercase;
    color: rgba(233, 224, 207, 0.55);
    background: transparent;
    border: 1px solid rgba(233, 224, 207, 0.22);
    border-radius: 3px;
    padding: 5px 10px;
    cursor: pointer;
    pointer-events: auto;
    transition: border-color 0.2s ease, color 0.2s ease;
}
#focus-toggle:hover { border-color: var(--amber); color: var(--amber); }
#focus-toggle.active { border-color: var(--teal); color: var(--teal); }
@media (max-width: 1100px) { #focus-toggle { top: 18px; right: 20px; } }

/* ---------- notes scratchpad ---------- */
#notes-panel textarea {
    font-family: 'JetBrains Mono', monospace !important;
    font-size: 0.88rem !important;
    color: #e9e0cf !important;
}
.notes-hint {
    font-family: 'JetBrains Mono', monospace;
    font-size: 0.64rem;
    color: rgba(233, 224, 207, 0.35);
    margin-top: -4px;
    margin-bottom: 8px;
}
"""

BRAND_SVG = """
<svg viewBox="0 0 100 100" xmlns="http://www.w3.org/2000/svg">
  <circle cx="50" cy="50" r="46" fill="none" stroke="#e8c27a" stroke-width="1.2" opacity="0.7"/>
  <path d="M50 4 L54 46 L96 50 L54 54 L50 96 L46 54 L4 50 L46 46 Z" fill="none" stroke="#c2703d" stroke-width="1.4"/>
  <rect x="34" y="34" width="32" height="32" fill="none" stroke="#2c8c86" stroke-width="1.6"/>
  <circle cx="50" cy="50" r="6" fill="#e8c27a"/>
</svg>
"""

TOPBAR_HTML = f"""
<div class="topbar fixed-overlay">
    <div class="brand">{BRAND_SVG}<span>MediGraph</span></div>
    <div class="nav-mono">
        <span>Neo4j</span>
        <span>Groq</span>
        <span>Cypher</span>
    </div>
</div>
<button id="focus-toggle" class="fixed-overlay" title="Toggle focus mode">Focus mode</button>
"""

SIDE_RAIL_HTML = """
<div class="side-rail left fixed-overlay">
    <div class="rail-line"></div>
    <div class="ring">‹</div>
    <div class="rail-line"></div>
</div>
<div class="side-rail right fixed-overlay">
    <div class="rail-line"></div>
    <div class="ring">›</div>
    <div class="rail-line"></div>
</div>
"""

PULSE_MOTIF_HTML = """
<div class="pulse-motif fixed-overlay">
<svg viewBox="0 0 400 400" xmlns="http://www.w3.org/2000/svg">
  <circle cx="200" cy="200" r="170" fill="none" stroke="rgba(233,224,207,0.14)" stroke-width="1" stroke-dasharray="2 10"/>
  <circle cx="200" cy="200" r="120" fill="none" stroke="rgba(44,140,134,0.25)" stroke-width="1"/>
  <path class="ecg-line" d="M20,210 L120,210 L140,140 L165,270 L190,90 L215,210 L380,210"
        fill="none" stroke="#e8c27a" stroke-width="2.5" stroke-linejoin="round" stroke-linecap="round"/>
  <circle cx="120" cy="210" r="4" fill="#c2703d"/>
  <circle cx="190" cy="90" r="4" fill="#2c8c86"/>
  <circle cx="215" cy="210" r="4" fill="#e8c27a"/>
  <circle cx="290" cy="210" r="3.5" fill="#2c8c86"/>
  <circle cx="80" cy="140" r="3" fill="#e8c27a"/>
  <circle cx="300" cy="130" r="3" fill="#c2703d"/>
  <line x1="120" y1="210" x2="80" y2="140" stroke="rgba(233,224,207,0.15)" stroke-width="1"/>
  <line x1="215" y1="210" x2="290" y2="210" stroke="rgba(233,224,207,0.15)" stroke-width="1"/>
  <line x1="215" y1="210" x2="300" y2="130" stroke="rgba(233,224,207,0.15)" stroke-width="1"/>
</svg>
</div>
"""

NEURON_TREE_SVG = """
<svg class="neuron-tree" viewBox="0 0 300 340" xmlns="http://www.w3.org/2000/svg">
  <path d="M150 340 L150 220" stroke="#3a2530" stroke-width="6" stroke-linecap="round"/>
  <path d="M150 240 L110 200 M150 230 L190 190 M150 220 L150 180" stroke="#3a2530" stroke-width="3" fill="none"/>
  <g stroke="#c25c6e" stroke-width="1.1" fill="none" opacity="0.8">
    <path d="M150 220 Q120 190 100 150 Q90 120 70 100"/>
    <path d="M150 220 Q170 185 165 140 Q160 100 180 70"/>
    <path d="M150 210 Q140 170 110 160 Q80 150 55 130"/>
    <path d="M150 210 Q160 165 195 155 Q220 148 245 125"/>
    <path d="M150 200 Q150 150 150 110 Q150 80 150 50"/>
    <path d="M100 150 Q80 130 60 135"/>
    <path d="M180 70 Q200 55 220 60"/>
    <path d="M55 130 Q35 120 20 128"/>
    <path d="M245 125 Q265 118 280 128"/>
  </g>
  <g fill="#e8c27a">
    <circle cx="70" cy="100" r="4"/>
    <circle cx="180" cy="70" r="4.5"/>
    <circle cx="55" cy="130" r="3.5"/>
    <circle cx="245" cy="125" r="3.5"/>
    <circle cx="150" cy="50" r="5"/>
    <circle cx="60" cy="135" r="3"/>
    <circle cx="220" cy="60" r="3"/>
    <circle cx="20" cy="128" r="2.5"/>
    <circle cx="280" cy="128" r="2.5"/>
    <circle cx="100" cy="150" r="3.5"/>
    <circle cx="195" cy="155" r="3.5"/>
  </g>
</svg>
"""

SCENE_HTML = f"""
<div class="scene fixed-overlay">
    <div class="glow"></div>
    <div class="grain"></div>
    <div class="grid-overlay"></div>
    <div class="spotlight" id="cursor-spotlight"></div>
    {NEURON_TREE_SVG}
</div>
"""

TICKER_ITEMS = [
    ("AVG. QUERY TIME", "0.8s"),
    ("CYPHER GENERATED", "LIVE"),
    ("GRAPH ENGINE", "NEO4J"),
    ("MODEL", "LLAMA 3.3 70B"),
    ("RELATIONSHIP TYPES", "5"),
    ("STATUS", "ONLINE"),
    ("DATA SOURCE", "HEALTHCARE DATASET"),
]

SESSION_TICKER_ITEMS = [
    ("QUESTIONS ASKED", "questions-asked-stat", "0"),
    ("SESSION TIME", "session-time-stat", "0:00"),
]


def render_ticker():
    items_html = "".join(
        f'<span class="ticker-item"><span class="ticker-label">{label}</span>'
        f'<span class="ticker-value">{value}</span></span><span class="ticker-dot">◆</span>'
        for label, value in TICKER_ITEMS
    )
    session_html = "".join(
        f'<span class="ticker-item"><span class="ticker-label">{label}</span>'
        f'<span class="ticker-value {elid}">{value}</span></span><span class="ticker-dot">◆</span>'
        for label, elid, value in SESSION_TICKER_ITEMS
    )
    items_html = session_html + items_html
    return f"""
    <div class="live-ticker fixed-overlay">
        <span class="live-tag">● LIVE</span>
        <div class="ticker-track">
            <div class="ticker-seq">{items_html}</div>
            <div class="ticker-seq">{items_html}</div>
        </div>
    </div>
    """


def render_stat_row():
    pat_count, dis_count, med_count, doc_count, hos_count, edge_count = get_graph_stats()
    return f"""
    <div class="stat-row">
        <div class="stat-chip">
            <div class="stat-number">{pat_count}</div>
            <div class="stat-label">Patients</div>
        </div>
        <div class="stat-chip">
            <div class="stat-number">{dis_count}</div>
            <div class="stat-label">Diseases</div>
        </div>
        <div class="stat-chip">
            <div class="stat-number">{med_count}</div>
            <div class="stat-label">Medicines</div>
        </div>
        <div class="stat-chip">
            <div class="stat-number">{doc_count}</div>
            <div class="stat-label">Doctors</div>
        </div>
        <div class="stat-chip">
            <div class="stat-number">{hos_count}</div>
            <div class="stat-label">Hospitals</div>
        </div>
        <div class="stat-chip">
            <div class="stat-number">{edge_count}</div>
            <div class="stat-label">Connections</div>
        </div>
    </div>
    """


def render_stat_row_placeholder():
    """Static placeholder shown instantly at build time -- no DB call."""
    return """
    <div class="stat-row">
        <div class="stat-chip"><div class="stat-number">···</div><div class="stat-label">Patients</div></div>
        <div class="stat-chip"><div class="stat-number">···</div><div class="stat-label">Diseases</div></div>
        <div class="stat-chip"><div class="stat-number">···</div><div class="stat-label">Medicines</div></div>
        <div class="stat-chip"><div class="stat-number">···</div><div class="stat-label">Doctors</div></div>
        <div class="stat-chip"><div class="stat-number">···</div><div class="stat-label">Hospitals</div></div>
        <div class="stat-chip"><div class="stat-number">···</div><div class="stat-label">Connections</div></div>
    </div>
    """


HEAD_SCRIPT = """
<script>
window.addEventListener('DOMContentLoaded', function () {

    function portal() {
        document.querySelectorAll('.fixed-overlay').forEach(function (el) {
            if (el.parentElement !== document.body) {
                document.body.appendChild(el);
            }
        });
    }
    portal();
    setTimeout(portal, 300);
    setTimeout(portal, 1200);

    function ensureAmenities() {
        if (!document.getElementById('scroll-progress')) {
            var bar = document.createElement('div');
            bar.id = 'scroll-progress';
            document.body.appendChild(bar);
        }
        if (!document.getElementById('back-to-top')) {
            var btn = document.createElement('button');
            btn.id = 'back-to-top';
            btn.title = 'Back to top (Esc)';
            btn.innerHTML = '&uarr;';
            btn.onclick = function () { window.scrollTo({ top: 0, behavior: 'smooth' }); };
            document.body.appendChild(btn);
        }
        if (!document.getElementById('toast-stack')) {
            var stack = document.createElement('div');
            stack.id = 'toast-stack';
            document.body.appendChild(stack);
        }
    }
    ensureAmenities();
    setTimeout(ensureAmenities, 300);

    function onScroll() {
        var doc = document.documentElement;
        var scrollTop = window.scrollY || doc.scrollTop;
        var max = (doc.scrollHeight - doc.clientHeight) || 1;
        var pct = Math.min(100, Math.max(0, (scrollTop / max) * 100));
        var bar = document.getElementById('scroll-progress');
        if (bar) bar.style.width = pct + '%';
        var btn = document.getElementById('back-to-top');
        if (btn) {
            if (scrollTop > 400) btn.classList.add('visible');
            else btn.classList.remove('visible');
        }
    }
    window.addEventListener('scroll', onScroll, { passive: true });
    onScroll();

    window.mgToast = function (msg) {
        var stack = document.getElementById('toast-stack');
        if (!stack) return;
        var t = document.createElement('div');
        t.className = 'toast';
        t.textContent = msg;
        stack.appendChild(t);
        setTimeout(function () { t.remove(); }, 2800);
    };

    var RECENT_KEY = 'medigraph_recent_questions';
    function getRecent() {
        try { return JSON.parse(localStorage.getItem(RECENT_KEY)) || []; }
        catch (e) { return []; }
    }
    function addRecent(q) {
        q = q.trim();
        if (!q) return;
        var list = getRecent().filter(function (x) { return x !== q; });
        list.unshift(q);
        list = list.slice(0, 6);
        try { localStorage.setItem(RECENT_KEY, JSON.stringify(list)); } catch (e) {}
        renderRecent();
    }
    function findTextbox() {
        var el = document.querySelector('#question-box textarea');
        return el;
    }
    function findAskBtn() {
        return document.querySelector('#ask-btn button');
    }
    function renderRecent() {
        var wrap = document.getElementById('recent-chips');
        var header = document.getElementById('recent-header');
        if (!wrap) return;
        var list = getRecent();
        wrap.innerHTML = '';
        if (header) header.classList.toggle('visible', list.length > 0);
        list.forEach(function (q) {
            var chip = document.createElement('span');
            chip.className = 'recent-chip';
            chip.textContent = q;
            chip.onclick = function () {
                var box = findTextbox();
                if (!box) return;
                box.value = q;
                box.dispatchEvent(new Event('input', { bubbles: true }));
                box.focus();
            };
            wrap.appendChild(chip);
        });
    }

    function trySetupRecent() {
        if (document.getElementById('recent-chips')) {
            renderRecent();
        } else {
            setTimeout(trySetupRecent, 400);
        }
    }
    trySetupRecent();

    document.addEventListener('click', function (e) {
        var askBtn = findAskBtn();
        if (askBtn && (e.target === askBtn || askBtn.contains(e.target))) {
            var box = findTextbox();
            if (box && box.value.trim()) addRecent(box.value);
        }
    }, true);

    function updateCounter() {
        var box = findTextbox();
        var counter = document.getElementById('char-counter');
        if (box && counter) counter.textContent = box.value.length + ' chars';
    }
    document.addEventListener('input', function (e) {
        if (e.target && e.target.matches('#question-box textarea')) updateCounter();
    });
    setTimeout(updateCounter, 500);

    document.addEventListener('keydown', function (e) {
        var box = findTextbox();
        var tag = (document.activeElement && document.activeElement.tagName) || '';

        if (e.key === '/' && tag !== 'TEXTAREA' && tag !== 'INPUT') {
            e.preventDefault();
            if (box) box.focus();
        }

        if ((e.metaKey || e.ctrlKey) && e.key === 'Enter') {
            var askBtn = findAskBtn();
            if (askBtn && !askBtn.disabled) askBtn.click();
        }

        if (e.key === 'Escape') {
            if (document.activeElement) document.activeElement.blur();
            window.scrollTo({ top: 0, behavior: 'smooth' });
        }
    });

    var spotlightTicking = false;
    var lastX = 50, lastY = 35;
    window.addEventListener('mousemove', function (e) {
        lastX = (e.clientX / window.innerWidth) * 100;
        lastY = (e.clientY / window.innerHeight) * 100;
        if (!spotlightTicking) {
            spotlightTicking = true;
            requestAnimationFrame(function () {
                document.documentElement.style.setProperty('--mx', lastX + '%');
                document.documentElement.style.setProperty('--my', lastY + '%');
                spotlightTicking = false;
            });
        }
    }, { passive: true });

    var answerObserverSetup = false;
    function setupAnswerObserver() {
        var answerEl = document.getElementById('answer-box-anchor');
        if (!answerEl || answerObserverSetup) return;
        answerObserverSetup = true;
        var obs = new MutationObserver(function () {
            answerEl.scrollIntoView({ behavior: 'smooth', block: 'center' });
        });
        obs.observe(answerEl, { childList: true, subtree: true });
    }
    setTimeout(setupAnswerObserver, 800);

    function trySetupFocusToggle() {
        var btn = document.getElementById('focus-toggle');
        if (!btn) { setTimeout(trySetupFocusToggle, 400); return; }
        btn.addEventListener('click', function () {
            document.body.classList.toggle('focus-mode');
            btn.classList.toggle('active');
        });
    }
    trySetupFocusToggle();

    var idleTimer = null;
    function resetIdle() {
        document.body.classList.remove('idle-dim');
        clearTimeout(idleTimer);
        idleTimer = setTimeout(function () {
            if (!document.body.classList.contains('focus-mode')) {
                document.body.classList.add('idle-dim');
            }
        }, 45000);
    }
    ['mousemove', 'keydown', 'click', 'scroll', 'touchstart'].forEach(function (ev) {
        window.addEventListener(ev, resetIdle, { passive: true });
    });
    resetIdle();

    var sessionStart = Date.now();
    var questionsAsked = 0;
    function updateSessionStats() {
        var elapsed = Math.floor((Date.now() - sessionStart) / 1000);
        var mins = Math.floor(elapsed / 60);
        var secs = elapsed % 60;
        var timeStr = mins + ':' + (secs < 10 ? '0' : '') + secs;
        document.querySelectorAll('.session-time-stat').forEach(function (el) {
            el.textContent = timeStr;
        });
        document.querySelectorAll('.questions-asked-stat').forEach(function (el) {
            el.textContent = String(questionsAsked);
        });
    }
    setInterval(updateSessionStats, 1000);
    document.addEventListener('click', function (e) {
        var askBtn = findAskBtn();
        if (askBtn && (e.target === askBtn || askBtn.contains(e.target))) {
            questionsAsked += 1;
        }
    }, true);

    function applyGreeting() {
        var sub = document.querySelector('#title-block p');
        if (!sub) { setTimeout(applyGreeting, 400); return; }
        var hour = new Date().getHours();
        var greeting = hour < 12 ? 'Good morning' : (hour < 18 ? 'Good afternoon' : 'Good evening');
        sub.textContent = greeting + ' — ask about patients, doctors, hospitals, and diagnoses in plain english, ' +
            'answered live from a hand-built Neo4j knowledge graph.';
    }
    applyGreeting();

    var TIPS = [
        'Ask a question to see the answer here.',
        'Try: "how many patients have Cancer?"',
        'You can ask about a specific patient, e.g. "what medication was Bobby Jackson prescribed?"',
        'Ask about doctors or hospitals, e.g. "which doctor treated the most patients?"',
        'Ask about billing, e.g. "what is the average billing amount for Cancer patients?"',
        'Ask about test results or admission type, e.g. "which patients have abnormal test results?"',
        'Check "Behind the scenes" below to see the generated Cypher query.',
        'Your answers this session are saved in the Session history panel.'
    ];
    var tipIndex = 0;
    function rotateTip() {
        var el = document.getElementById('answer-empty-tip');
        if (!el) return;
        el.classList.add('fading');
        setTimeout(function () {
            tipIndex = (tipIndex + 1) % TIPS.length;
            var freshEl = document.getElementById('answer-empty-tip');
            if (freshEl) {
                freshEl.textContent = TIPS[tipIndex];
                freshEl.classList.remove('fading');
            }
        }, 400);
    }
    setInterval(rotateTip, 4500);

    var DRAFT_KEY = 'medigraph_draft_question';
    function trySetupDraft() {
        var box = findTextbox();
        if (!box) { setTimeout(trySetupDraft, 400); return; }
        try {
            var saved = localStorage.getItem(DRAFT_KEY);
            if (saved && !box.value) {
                box.value = saved;
                box.dispatchEvent(new Event('input', { bubbles: true }));
            }
        } catch (e) {}
        box.addEventListener('input', function () {
            try { localStorage.setItem(DRAFT_KEY, box.value); } catch (e) {}
        });
    }
    trySetupDraft();
    document.addEventListener('click', function (e) {
        var askBtn = findAskBtn();
        if (askBtn && (e.target === askBtn || askBtn.contains(e.target))) {
            try { localStorage.removeItem(DRAFT_KEY); } catch (e) {}
        }
    }, true);

    var NOTES_KEY = 'medigraph_notes';
    function trySetupNotes() {
        var notesBox = document.querySelector('#notes-box textarea');
        if (!notesBox) { setTimeout(trySetupNotes, 500); return; }
        try {
            var saved = localStorage.getItem(NOTES_KEY);
            if (saved) {
                notesBox.value = saved;
                notesBox.dispatchEvent(new Event('input', { bubbles: true }));
            }
        } catch (e) {}
        notesBox.addEventListener('input', function () {
            try { localStorage.setItem(NOTES_KEY, notesBox.value); } catch (e) {}
        });
    }
    trySetupNotes();
});
</script>
"""

print("Building Gradio Blocks UI (no DB calls in this step)...", flush=True)

with gr.Blocks(theme=THEME, css=CUSTOM_CSS, title="MediGraph — Patient Records Explorer", head=HEAD_SCRIPT) as demo:
    gr.HTML(SCENE_HTML)
    gr.HTML(PULSE_MOTIF_HTML)
    gr.HTML(TOPBAR_HTML)
    gr.HTML(SIDE_RAIL_HTML)

    with gr.Column(elem_id="title-block"):
        gr.HTML('<div class="index-tag"><span class="num">N.01</span> System Overview</div><div class="tick-rule"></div>')
        gr.Markdown('<span class="eyebrow">Knowledge graph · Query engine</span>', elem_classes="raw-html-md")
        gr.Markdown("# MEDI<span>GRAPH</span>")
        gr.Markdown('<span class="sub-caps">For the questions your hospital records can\'t answer</span>', elem_classes="raw-html-md")
        gr.Markdown(
            "Ask about patients, doctors, hospitals, and diagnoses in plain english — "
            "answered live from a hand-built Neo4j knowledge graph."
        )
        gr.HTML(
            """
            <div class="badge-row">
                <span class="badge">Neo4j</span>
                <span class="badge">Groq · Llama 3.3 70B</span>
                <span class="badge">Patient → Disease → Medicine</span>
                <span class="badge">1,000 Hospital Records</span>
            </div>
            """
        )
        # Placeholder only -- NO Neo4j call at build time. Real numbers load
        # after the app is already up, via demo.load() below.
        stat_row_box = gr.HTML(render_stat_row_placeholder())

    with gr.Row(elem_id="main-content-row"):
        with gr.Column(scale=1, elem_classes="glass-panel hud"):
            gr.HTML('<div class="index-tag"><span class="num">N.02</span> Ask</div>')
            question_box = gr.Textbox(
                label="Your question",
                placeholder="e.g. how many patients have Cancer?",
                lines=2,
                elem_id="question-box",
            )
            gr.HTML(
                """
                <div class="input-meta">
                    <span id="char-counter">0 chars</span>
                    <span>Ctrl/Cmd + Enter to ask · "/" to focus · Esc to reset</span>
                </div>
                <div id="recent-header" class="recent-header">Recent</div>
                <div id="recent-chips"></div>
                """
            )
            with gr.Row():
                ask_btn = gr.Button("Ask MediGraph", variant="primary", scale=2, elem_id="ask-btn")
                clear_btn = gr.ClearButton([question_box], value="Clear", scale=1)

            gr.HTML('<div class="qq-header"><span>Quick queries</span></div>')
            with gr.Row(elem_classes="qq-row", equal_height=True):
                qq_buttons = []
                initial_picks = random.sample(QUESTION_POOL, 5)
                for pick in initial_picks:
                    with gr.Column(elem_classes="qq-btn-wrap", min_width=0):
                        b = gr.Button(pick, elem_classes="qq-btn", size="sm")
                        qq_buttons.append(b)
                refresh_btn = gr.Button("⟳", elem_id="refresh-btn")

            for b in qq_buttons:
                b.click(fn=lambda x: x, inputs=b, outputs=question_box)
            refresh_btn.click(fn=shuffle_examples, outputs=qq_buttons)

            with gr.Accordion("Notes (saved locally on this device)", open=False, elem_id="notes-panel"):
                gr.HTML('<div class="notes-hint">Freeform scratchpad — persists across reloads via your browser only.</div>')
                notes_box = gr.Textbox(
                    show_label=False,
                    lines=4,
                    placeholder="Jot down anything worth remembering while you explore…",
                    elem_id="notes-box",
                )

        with gr.Column(scale=1, elem_classes="glass-panel hud"):
            gr.HTML('<div class="index-tag"><span class="num">N.03</span> Answer</div><div id="answer-box-anchor"></div>')
            answer_box = gr.HTML(
                value="<div class='answer-empty' id='answer-empty-tip'>Ask a question to see the answer here.</div>",
                label="Answer",
            )
            with gr.Accordion("Session history", open=False):
                history_box = gr.HTML(value=render_history())
            with gr.Accordion("Behind the scenes (generated Cypher + raw data)", open=False):
                debug_box = gr.Textbox(show_label=False, lines=12)

    gr.HTML(
        """
        <div class="footer-row">
            <span>Manual Graph</span>
            <span>Not Medical Advice</span>
            <span>Built With Neo4j + Groq</span>
        </div>
        """
    )
    gr.HTML(render_ticker())

    ask_btn.click(
        fn=ask_question,
        inputs=question_box,
        outputs=[answer_box, debug_box, history_box, ask_btn],
    )
    question_box.submit(
        fn=ask_question,
        inputs=question_box,
        outputs=[answer_box, debug_box, history_box, ask_btn],
    )

    # Load real stats AFTER the page has already rendered and the server is
    # serving traffic -- this is what actually fixes the startup hang.
    demo.load(fn=render_stat_row, outputs=stat_row_box)

print("Blocks UI built. Calling demo.launch()...", flush=True)

if __name__ == "__main__":
    demo.launch(server_name="0.0.0.0", server_port=7860)