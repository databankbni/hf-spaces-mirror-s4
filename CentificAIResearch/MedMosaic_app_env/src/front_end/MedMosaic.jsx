const { useState, useMemo, useRef, useEffect } = React;

/* ============================================================================
   MedMosaic — interactive benchmark explorer  (FRONTEND ONLY · mock backend)
   Direction: deep "serious" red as accent over a calm neutral — premium, not
   fire-engine. Panels lift on hover; sections reveal on scroll; the waveform
   breathes. Type: Fraunces (display) · Hanken Grotesk (body) · JetBrains Mono.
   Backend seam: runInference() near the bottom.
   ========================================================================== */

const DISPLAY = "'Fraunces', Georgia, 'Times New Roman', serif";
const BODY = "'Hanken Grotesk', ui-sans-serif, system-ui, sans-serif";
const MONO = "'JetBrains Mono', ui-monospace, Menlo, Consolas, monospace";

// ---- accent palettes — Red (default) ⟷ Centific Pink (#EF43B3) -----------
const ACCENTS = {
  red: {
    light: { red: "#B4301F", redDeep: "#8E2417", redFaint: "rgba(180,48,31,0.07)" },
    dark: { red: "#E14B3A", redDeep: "#C7402F", redFaint: "rgba(225,75,58,0.12)" },
    headerLight: "#B4301F",
    headerDark: "radial-gradient(620px 300px at 18% -28%, rgba(255,120,95,0.20), transparent 70%), #A82C1B",
    icon: "#B4301F", chip: "rgba(180,48,31,0.09)",
    glowLight: "rgba(180,48,31,0.04)", glowDark: "rgba(225,75,58,0.055)",
  },
  // Centific brand — Brilliant Rose #EF43B3 (single accent). Deeper shade only
  // for small text/icons that need contrast on white; brighter on dark.
  pink: {
    light: { red: "#EF43B3", redDeep: "#C71B82", redFaint: "rgba(239,67,179,0.08)" },
    dark: { red: "#EF43B3", redDeep: "#F26FC4", redFaint: "rgba(239,67,179,0.14)" },
    headerLight: "#EF43B3",
    headerDark: "radial-gradient(620px 300px at 18% -28%, rgba(255,150,210,0.22), transparent 70%), #D81F8C",
    icon: "#EF43B3", chip: "rgba(239,67,179,0.10)",
    glowLight: "rgba(239,67,179,0.05)", glowDark: "rgba(239,67,179,0.06)",
  },
};

// ---- theme tokens ----------------------------------------------------------
const makeTokens = (dark, accent = "red") => {
  const a = ACCENTS[accent][dark ? "dark" : "light"];
  return dark ? {
  bg: "#0E0C0B", panel: "#181413", panel2: "#211B19", line: "#352B27", lineHover: "#523A33",
  text: "#F4EEE8", soft: "#D2C4BE", muted: "#9C8C86",
  red: a.red, redDeep: a.redDeep, redFaint: a.redFaint,
  sound: "#5FA39B", good: "#7DB078", bad: "#CA6151",
  goodBg: "rgba(125,176,120,0.16)", badBg: "rgba(202,97,81,0.16)",
  shadow: "0 1px 2px rgba(0,0,0,0.45)", shadowHover: "0 16px 34px -16px rgba(0,0,0,0.75)",
  glow: "none",
} : {
  // light theme = white page, accent masthead handled separately in the header
  bg: "#FCFBFA", panel: "#FFFFFF", panel2: "#F2F1EE", line: "#E5E2DB", lineHover: "#D3CFC6",
  text: "#1A1413", soft: "#46403A", muted: "#7C746C",
  red: a.red, redDeep: a.redDeep, redFaint: a.redFaint,
  sound: "#2C6C66", good: "#477640", bad: "#A8402F",
  goodBg: "rgba(71,118,64,0.12)", badBg: "rgba(168,64,47,0.10)",
  shadow: "0 1px 2px rgba(0,0,0,0.06)", shadowHover: "0 18px 36px -18px rgba(0,0,0,0.20)",
  glow: "none",
  };
};

// ---- 10 QA columns + weighted avg ------------------------------------------
const COLS = [
  { key: "wavg",  i: 0,  code: "WAvg",  full: "Weighted average" },
  { key: "lf",    i: 1,  code: "LF",    full: "MCQ · Long-Form" },
  { key: "cough", i: 2,  code: "Cgh",   full: "MCQ · Sound · Cough" },
  { key: "heart", i: 3,  code: "Hrt",   full: "MCQ · Sound · Heart" },
  { key: "lung",  i: 4,  code: "Lng",   full: "MCQ · Sound · Lung" },
  { key: "sp",    i: 5,  code: "Sp",    full: "MCQ · Speech" },
  { key: "spsd",  i: 6,  code: "S+S",   full: "MCQ · Speech + Sound" },
  { key: "mt",    i: 7,  code: "MT",    full: "Multi-Turn" },
  { key: "oesp",  i: 8,  code: "OE-S",  full: "Open-Ended · Speech" },
  { key: "oesd",  i: 9,  code: "OE-SS", full: "Open-Ended · Speech+Sound" },
  { key: "voice", i: 10, code: "Voice", full: "Voice QA" },
];

const MODELS = [
  { name: "Audio-Flamingo-3", v: [24.1, 8.1, 26.2, 37.8, 37.9, 10.7, 12.6, 26.7, 55.2, 37.9, 0.1] },
  { name: "Audio-Reasoner",   v: [32.8, 14.4, 48.1, 35.6, 41.7, 23.7, 29.1, 30.0, 51.2, 40.9, 9.9] },
  { name: "Baichuan-Omni",    v: [38.6, 36.8, 43.6, 26.6, 33.0, 43.5, 32.8, 53.9, 57.6, 47.5, 31.5] },
  { name: "DeSTA2.5-Audio",   v: [41.0, 24.9, 20.2, 37.1, 44.6, 49.4, 41.2, 39.4, 56.0, 45.4, 9.1] },
  { name: "GAMA",             v: [23.2, 11.4, 33.6, 36.6, 39.1, 12.7, 12.9, 35.0, 38.1, 29.1, 8.9] },
  { name: "Gemini-2.5-Flash", v: [60.5, 73.6, 52.8, 47.2, 51.6, 66.6, 60.2, 78.3, 74.8, 68.2, 52.7] },
  { name: "Gemini-2.5-Pro",   v: [68.1, 67.4, 67.0, 61.7, 52.8, 68.0, 68.3, 76.7, 79.2, 73.5, 70.3] },
  { name: "Gemma-3n-8B",      v: [42.1, 24.5, 48.0, 42.0, 47.9, 42.8, 33.3, 45.0, 64.8, 51.1, 10.2] },
  { name: "GPT-4o-Audio",     v: [35.7, 58.7, 2.1, 3.2, 4.1, 57.8, 35.2, 76.1, 60.8, 53.3, 43.9] },
  { name: "Kimi-Audio",       v: [36.4, 36.3, 42.2, 36.6, 40.7, 35.0, 26.0, 72.2, 55.8, 49.5, 20.1] },
  { name: "Phi-4-MM",         v: [37.3, 24.7, 47.9, 41.3, 40.3, 32.8, 26.6, 55.6, 54.3, 46.6, 30.6] },
  { name: "Qwen-Omni-7B",     v: [42.8, 39.0, 48.4, 33.8, 36.6, 52.7, 32.5, 65.0, 57.0, 47.6, 29.9] },
  { name: "R1-AQA",           v: [20.8, 7.4, 31.3, 27.9, 31.3, 11.5, 14.5, 23.3, 38.1, 29.1, 3.3] },
];
const colMax = COLS.map((c) => Math.max(...MODELS.map((m) => m.v[c.i])));

// ---- scatter axes — matches the paper's Figure 4 construction --------------
// Sound axis  = QA-pair-weighted avg of Heart, Cough, Lung   (counts 9729/3882/585)
// Speech axis = QA-pair-weighted avg of Speech, Long-Form,   (counts 11754/1074/
//               Multi-Turn, Voice QA                                  60/1812)
// Speech+Sound and Open-Ended are excluded, as in the paper.
const SND = { heart: 9729, cough: 3882, lung: 585 }, SND_T = 14196;
const SPK = { sp: 11754, lf: 1074, mt: 60, voice: 1812 }, SPK_T = 14700;
const scatterData = MODELS.map((m) => {
  const sound = (m.v[3] * SND.heart + m.v[2] * SND.cough + m.v[4] * SND.lung) / SND_T;
  const speech = (m.v[5] * SPK.sp + m.v[1] * SPK.lf + m.v[7] * SPK.mt + m.v[10] * SPK.voice) / SPK_T;
  const diff = speech - sound;
  const lean = diff > 20 ? "speech" : diff < -20 ? "sound" : "balanced";
  const flag = ["GPT-4o-Audio", "Audio-Flamingo-3", "Gemini-2.5-Pro", "Gemini-2.5-Flash", "Qwen-Omni-7B"].includes(m.name);
  return { name: m.name, sound: +sound.toFixed(1), speech: +speech.toFixed(1), lean, flag };
});

// ---- example questions (real items from paper Tables 3 & 4) ----------------
const Q = {
  lf: [
    { id: "lf1", q: "What does the conversational evidence specifically reveal about the patient's chest pain?",
      opts: ["Sharp pain radiating to the arm", "Dull pressure radiating to the arm", "Dull pressure with jaw discomfort", "Dull pressure with no radiating component", "Sharp pain confined to the sternum", "Burning pain worsened by breathing", "Pressure relieved entirely by rest", "Aching pain spreading to the shoulder", "Tightness triggered only by exertion", "Sharp pain radiating to the back"], gt: 3 },
    { id: "lf2", q: "[sample] Across the consultation, which detail most shifts the working diagnosis away from a benign cause?", opts: ["Placeholder distractor one", "Placeholder distractor two", "Placeholder — real item to be supplied"], gt: 2 },
  ],
  cough: [
    { id: "cg1", q: "What is the primary acoustic character of the coughing events observed in this recording?",
      opts: ["Single, isolated cough with a low-pitched, barking resonance", "Frequent, loose coughs with a distinct low-frequency bubbling sound", "Repetitive, clustered bursts with a dry, sharp quality followed by a sharp inhalation", "Abrupt, non-resonant dry coughs occurring at regular intervals", "Weak, suppressed coughing efforts with prolonged expiratory wheeze", "Rapid sequence of wet coughs followed by a quiet, effortless breath", "Deep, hollow barking coughs without an inspiratory sound", "Single explosive cough with a prolonged recovery phase", "Intermittent dry coughs with no clustered paroxysmal structure", "Sharp, non-resonant coughs followed by low-frequency gurgling"], gt: 2 },
    { id: "cg2", q: "[sample] Does the recovery breathing after the bout suggest a paroxysmal pattern?", opts: ["Placeholder distractor one", "Placeholder distractor two", "Placeholder — real item to be supplied"], gt: 0 },
  ],
  heart: [
    { id: "ht1", q: "Based on the rhythmic identification of the S1 and S2 cardiac anchors, where is the abnormal acoustic energy located in the cardiac cycle?",
      opts: ["In the systolic interval between S1 and S2", "In the diastolic interval between S2 and the next S1", "Preceding the S1 heart sound in late diastole", "Overlapping S1 and continuing into early diastole", "Throughout both the systolic and diastolic intervals", "Only at the onset of the S2 heart sound", "Within the silent period following the S2 heart sound", "Intermittently between S1 and the next S1", "Isolated strictly to the mid-diastolic phase", "No abnormal energy is detected in the cycle"], gt: 0 },
    { id: "ht2", q: "[sample] Is the beat-to-beat spacing regular, or does it carry an arrhythmia cue?", opts: ["Placeholder distractor one", "Placeholder distractor two", "Placeholder — real item to be supplied"], gt: 1 },
  ],
  lung: [
    { id: "lg1", q: "Based on the provided audio, how are the primary adventitious sounds best categorized?",
      opts: ["Continuous, musical, high-pitched sounds", "Discontinuous, explosive, high-pitched sounds", "Continuous, non-musical, low-pitched sounds", "Discontinuous, non-musical, low-pitched sounds", "Prolonged absence of any respiratory sounds", "High-pitched, harsh sounds heard on inspiration only", "Low-pitched, grating sounds heard during inspiration", "Rhythmic, clicking sounds heard during expiration", "Sudden, gasping sounds followed by silence", "Normal, soft, rustling sounds of healthy lungs"], gt: 0 },
    { id: "lg2", q: "[sample] Do the sounds localize to the upper or the lower airway?", opts: ["Placeholder distractor one", "Placeholder distractor two", "Placeholder — real item to be supplied"], gt: 0 },
  ],
  sp: [
    { id: "sp1", q: "What mechanism is described as the primary source of collarbone discomfort during respiration?",
      opts: ["Minimal accessory muscle use during coughing reflects stable clavicle health", "Minimal primary muscle use during coughing reflects stable clavicle health", "Limited accessory muscle use during coughing suggests localized clavicle inflammation", "Limited primary muscle use during coughing suggests localized clavicle inflammation", "Excessive primary muscle use during coughing signifies mechanical clavicle strain", "Moderate primary muscle use during coughing signifies mechanical clavicle strain", "Excessive accessory muscle use during coughing signifies mechanical clavicle strain", "Moderate accessory muscle use during coughing signifies mechanical clavicle strain", "Intense primary muscle use during coughing signifies mechanical clavicle strain", "Intense accessory muscle use during coughing signifies mechanical clavicle strain"], gt: 6 },
    { id: "sp2", q: "[sample] What does the patient's hesitation imply about symptom onset?", opts: ["Placeholder distractor one", "Placeholder distractor two", "Placeholder — real item to be supplied"], gt: 0 },
  ],
  spsd: [
    { id: "ss1", q: "What do the patient's vocal pauses reveal about their medical history report?",
      opts: ["Firm vocal delivery suggests reliable recall of specific medical history details", "Rapid vocal pace indicates certain recall of specific medical history details", "Steady vocal rhythm suggests accurate recall of specific medical history details", "Resonant vocal quality reveals confident recall of specific medical history details", "Fluent vocal articulation indicates robust recall of specific medical history details", "Assertive vocal tone suggests definitive recall of specific medical history details", "Clear vocal clarity reveals precise recall of specific medical history details", "Direct vocal response indicates immediate recall of specific medical history details", "Hesitant vocal pauses indicate uncertain recall of specific medical history details", "Prompt vocal timing suggests clear recall of specific medical history details"], gt: 8 },
    { id: "ss2", q: "[sample] Does the embedded cough contradict the patient's stated breathing status?", opts: ["Placeholder distractor one", "Placeholder distractor two", "Placeholder — real item to be supplied"], gt: 1 },
  ],
  mt: [
    { id: "mt1", q: "What specific detail about the patient's abdominal pain suggests a functional or infectious motility issue rather than a localized, persistent inflammatory process?",
      opts: ["Pain is in the upper right quadrant", "Pain is constant and progressively worsening", "Pain radiates toward the patient's back", "Pain is a steady, burning sensation localized behind the navel", "Pain is a muscle-like cramp that fluctuates in intensity", "Pain is significantly relieved immediately after eating", "Pain is exclusively present during the act of defecation", "Pain is sharp, stabbing, and prevents deep breathing", "Pain is located primarily in the chest and throat area", "Pain is accompanied by a visible skin rash on the abdomen"], gt: 4 },
    { id: "mt2", q: "[sample] Given the prior turn, which follow-up risk is now most plausible?", opts: ["Placeholder distractor one", "Placeholder distractor two", "Placeholder — real item to be supplied"], gt: 2 },
  ],
  oesp: [
    { id: "oe1", q: "How do the patient's reported symptoms and audible cough inform the clinician's initial assessment of the situation's urgency?", opts: [], gt: null, open: true },
    { id: "oe2", q: "[sample] What does the patient's qualified phrasing suggest about the true severity of their condition?", opts: [], gt: null, open: true },
  ],
  oesd: [
    { id: "od1", q: "What does the interplay of breath sounds and the patient's word choice suggest about their respiratory status?", opts: [], gt: null, open: true },
    { id: "od2", q: "[sample] How does the background acoustic cue complicate the patient's stated complaint?", opts: [], gt: null, open: true },
  ],
  voice: [
    { id: "vq1", q: "The question is spoken inside the waveform after the consultation. Identify the clinical detail the vocalized prompt asks for.", opts: ["Vocalized-prompt option A", "Vocalized-prompt option B", "Vocalized-prompt option C", "Vocalized-prompt option D"], gt: 1, voice: true },
    { id: "vq2", q: "[sample] Answer the second vocalized question appended to the consultation segment.", opts: ["Placeholder option A", "Placeholder option B", "Placeholder option C"], gt: 0, voice: true },
  ],
};
const LETTER = (n) => String.fromCharCode(97 + n);
const INFER_MODELS = MODELS.map((m) => m.name);

// ---- live-backend helpers (inference tab is wired to FastAPI) --------------
// Multi-turn records carry no top-level question; build display text from turns.
function mtText(q) {
  if (!q) return "";
  if (q.question) return q.question;
  if (q.turns && q.turns.length) return q.turns.map((t) => `Turn ${t.turn}: ${t.question}`).join("\n\n");
  return "";
}
// Map a /predict response into the shape the result panel already renders.
function adaptResult(r) {
  const p = (r && r.prediction) || {};
  const ev = (r && r.evaluation) || {};
  if (p.error) return { reasoning: "Prediction error: " + p.error, answer: "—", groundTruth: "—", correct: false, open: false, refused: true, note: null };
  const task = r.task;
  if (task === "open_ended") {
    const overall = ev.scores && ev.scores.overall;
    return { open: true, refused: false, reasoning: p.reasoning || "", answer: p.predicted_answer || "",
      groundTruth: r.ground_truth || "—",
      correct: null, score: ev.accuracy != null ? +Number(ev.accuracy).toFixed(2) : null,
      note: overall ? overall.overall_assessment : null };
  }
  if (task === "multi_turn") {
    return { open: false, refused: false,
      reasoning: (p.per_turn || []).map((x) => `Turn ${x.turn}: ${x.reasoning || ""}`).join("\n\n") || p.reasoning || "",
      answer: p.predicted_answer || "", groundTruth: (ev.per_turn || []).map((x) => x.ground_truth_letter).join(" "),
      correct: ev.accuracy === 1, score: null,
      note: `${ev.turns_correct}/${ev.turns_total} turns correct · accuracy ${ev.accuracy}` };
  }
  // mcq / voice_qa
  return { open: false, refused: false, reasoning: p.reasoning || "", answer: p.predicted_answer || "—",
    groundTruth: ev.ground_truth_letter || "—", correct: !!ev.correct, score: null, note: null };
}

// ---- placeholder audio: a short WAV so the player works in the mock --------
function toneDataUri(seed) {
  let h = 0; for (let i = 0; i < seed.length; i++) h = (h * 31 + seed.charCodeAt(i)) >>> 0;
  const freq = 165 + (h % 170), rate = 8000, secs = 1.8, n = Math.floor(rate * secs);
  const buf = new Uint8Array(44 + n * 2), dv = new DataView(buf.buffer); let p = 0;
  const ws = (s) => { for (let i = 0; i < s.length; i++) dv.setUint8(p++, s.charCodeAt(i)); };
  const u32 = (v) => { dv.setUint32(p, v, true); p += 4; }, u16 = (v) => { dv.setUint16(p, v, true); p += 2; };
  ws("RIFF"); u32(36 + n * 2); ws("WAVE"); ws("fmt "); u32(16); u16(1); u16(1); u32(rate); u32(rate * 2); u16(2); u16(16); ws("data"); u32(n * 2);
  for (let i = 0; i < n; i++) {
    const env = Math.min(1, i / 400) * Math.min(1, (n - i) / 400);
    const s = (Math.sin(2 * Math.PI * freq * i / rate) + 0.3 * Math.sin(2 * Math.PI * freq * 2 * i / rate)) * 0.26 * env;
    dv.setInt16(p, Math.max(-1, Math.min(1, s)) * 32767, true); p += 2;
  }
  let bin = ""; for (let i = 0; i < buf.length; i++) bin += String.fromCharCode(buf[i]);
  return "data:audio/wav;base64," + btoa(bin);
}

// ============================================================================
//  BACKEND SEAM — replace this body with a real call; keep the return shape.
// ============================================================================
async function runInference({ model, catKey, question }) {
  await new Promise((r) => setTimeout(r, 1400));
  const m = MODELS.find((x) => x.name === model);
  const acc = m ? m.v[COLS.find((c) => c.key === catKey).i] : 50;
  const refuses = model === "GPT-4o-Audio" && ["cough", "heart", "lung"].includes(catKey);

  if (refuses) return {
    refused: true,
    reasoning: "The model declined to process the physiological waveform and returned no diagnostic interpretation.",
    answer: "—", groundTruth: question.gt != null ? LETTER(question.gt) : "—", correct: false,
    note: "Matches the paper: GPT-4o-Audio rejects a large share of heart, lung and cough clips, driving its 2–4% scores.",
  };
  const win = acc >= 55;
  const chosen = question.open ? null : (win ? question.gt : (question.gt === 0 ? 2 : 0));
  return {
    refused: false, open: !!question.open,
    reasoning:
      `1 · Isolate the relevant acoustic evidence from the clip.\n` +
      `2 · Align the cues to the clinical frame of the question.\n` +
      `3 · Weigh the close distractors, then commit.\n[mock trace · this cell scores ≈ ${acc}%]`,
    answer: question.open
      ? "The cough together with the patient's qualified phrasing points to a moderate-urgency presentation — same-day review is warranted rather than emergency escalation."
      : LETTER(chosen),
    groundTruth: question.open ? "graded 0–1 by an LLM judge" : LETTER(question.gt),
    correct: question.open ? null : chosen === question.gt,
    score: question.open ? (win ? 0.78 : 0.41) : null,
    note: null,
  };
}

// ---- icons -----------------------------------------------------------------
const Ico = {
  sun: (p) => (<svg viewBox="0 0 24 24" width={p.s || 18} height={p.s || 18} fill="none" stroke="currentColor" strokeWidth="1.7" strokeLinecap="round">
    <circle cx="12" cy="12" r="4" /><path d="M12 2v2M12 20v2M4 12H2M22 12h-2M5 5l1.5 1.5M17.5 17.5L19 19M19 5l-1.5 1.5M6.5 17.5L5 19" /></svg>),
  moon: (p) => (<svg viewBox="0 0 24 24" width={p.s || 18} height={p.s || 18} fill="none" stroke="currentColor" strokeWidth="1.7" strokeLinecap="round" strokeLinejoin="round">
    <path d="M20 14.5A8 8 0 0 1 9.5 4a7 7 0 1 0 10.5 10.5Z" /></svg>),
  play: (p) => (<svg viewBox="0 0 24 24" width={p.s || 16} height={p.s || 16} fill="currentColor"><path d="M7 5.5v13l11-6.5-11-6.5Z" /></svg>),
};

const SortGlyph = ({ state, t }) => (
  <svg viewBox="0 0 12 14" width="9" height="11" style={{ marginLeft: 4 }} aria-hidden>
    <path d="M6 1 L9.5 5 L2.5 5 Z" fill={state === "asc" ? t.red : t.muted} opacity={state === "asc" ? 1 : 0.4} />
    <path d="M6 13 L2.5 9 L9.5 9 Z" fill={state === "desc" ? t.red : t.muted} opacity={state === "desc" ? 1 : 0.4} />
  </svg>
);

// ---- scroll reveal (fail-safe: always reveals, observer only adds the delay)
function Reveal({ children, style }) {
  const ref = useRef(null); const [seen, setSeen] = useState(false);
  useEffect(() => {
    const el = ref.current;
    const fallback = setTimeout(() => setSeen(true), 450); // never stay hidden
    if (el && typeof IntersectionObserver !== "undefined") {
      const io = new IntersectionObserver(([e]) => {
        if (e.isIntersecting) { setSeen(true); clearTimeout(fallback); io.disconnect(); }
      }, { threshold: 0.06, rootMargin: "0px 0px -30px 0px" });
      io.observe(el);
      return () => { io.disconnect(); clearTimeout(fallback); };
    }
    return () => clearTimeout(fallback);
  }, []);
  return <div ref={ref} className={"mm-reveal" + (seen ? " in" : "")} style={style}>{children}</div>;
}

/* ---- living QA-type icons (animated SVG) ---------------------------------- */
const VB = (s) => ({ width: s, height: s, viewBox: "0 0 32 32" });
const ctr = { transformBox: "fill-box", transformOrigin: "center" };

const IcoHeart = ({ red, soft, s }) => (
  <svg {...VB(s)} fill="none">
    <path d="M16 26S5 19.5 5 12.6C5 8.9 7.7 6.6 10.4 6.6 12.4 6.6 14.5 7.9 16 10 17.5 7.9 19.6 6.6 21.6 6.6 24.3 6.6 27 8.9 27 12.6 27 19.5 16 26 16 26Z"
      stroke={red} strokeWidth="2" strokeLinejoin="round" style={{ ...ctr, animation: "mm-beat 1.1s ease-in-out infinite" }} />
    <polyline points="6,15 11,15 13,11 16,20 18,15 26,15" fill="none" stroke={soft} strokeWidth="1.5" strokeLinecap="round" strokeLinejoin="round"
      style={{ strokeDasharray: 64, animation: "mm-draw 2.2s ease-in-out infinite" }} />
  </svg>
);
const IcoLung = ({ red, soft, s }) => (
  <svg {...VB(s)} fill="none" stroke={soft} strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
    <path d="M16 5v8" stroke={red} />
    <g style={{ ...ctr, animation: "mm-breathe 2.6s ease-in-out infinite" }}>
      <path d="M13 13c0 4-1.2 5.2-3.4 8.2C7.7 24 5 24 5 20c0-4 1.2-7 3.4-9 2-1.8 4.6-.8 4.6 2z" />
      <path d="M19 13c0 4 1.2 5.2 3.4 8.2C24.3 24 27 24 27 20c0-4-1.2-7-3.4-9-2-1.8-4.6-.8-4.6 2z" />
    </g>
  </svg>
);
const IcoCough = ({ red, soft, s }) => (
  <svg {...VB(s)} fill="none">
    <circle cx="9" cy="16" r="4.2" stroke={soft} strokeWidth="2" />
    {[0, 1, 2].map((i) => (
      <path key={i} d="M14 10.5A8 8 0 0 1 14 21.5" stroke={red} strokeWidth="2" fill="none" strokeLinecap="round"
        style={{ ...ctr, animation: `mm-burst 1.6s ease-out ${i * 0.45}s infinite` }} />
    ))}
  </svg>
);
const IcoLong = ({ red, soft, s }) => (
  <svg {...VB(s)}>
    {Array.from({ length: 9 }).map((_, i) => (
      <rect key={i} x={4 + i * 2.9} y="9" width="1.8" height="14" rx="0.9" fill={i % 3 === 0 ? red : soft}
        style={{ ...ctr, animation: `mm-churn 1.2s ease-in-out ${i * 0.1}s infinite` }} />
    ))}
  </svg>
);
const IcoSpeech = ({ red, soft, s }) => (
  <svg {...VB(s)} fill="none">
    <path d="M5 10a3 3 0 0 1 3-3h16a3 3 0 0 1 3 3v8a3 3 0 0 1-3 3H13l-5 4.5V21H8a3 3 0 0 1-3-3z" stroke={soft} strokeWidth="2" strokeLinejoin="round" />
    {[0, 1, 2].map((i) => (
      <circle key={i} cx={11 + i * 5} cy="14" r="1.7" fill={red} style={{ animation: `mm-blink 1.3s ease-in-out ${i * 0.2}s infinite` }} />
    ))}
  </svg>
);
const IcoSpeechSound = ({ red, soft, s }) => (
  <svg {...VB(s)} fill="none">
    <path d="M5 10a3 3 0 0 1 3-3h16a3 3 0 0 1 3 3v8a3 3 0 0 1-3 3H13l-5 4.5V21H8a3 3 0 0 1-3-3z" stroke={soft} strokeWidth="2" strokeLinejoin="round" />
    {Array.from({ length: 5 }).map((_, i) => (
      <rect key={i} x={9 + i * 3} y="10" width="1.6" height="8" rx="0.8" fill={red}
        style={{ ...ctr, animation: `mm-churn 1s ease-in-out ${i * 0.12}s infinite` }} />
    ))}
  </svg>
);
const IcoMulti = ({ red, soft, s }) => (
  <svg {...VB(s)} fill="none" strokeLinejoin="round">
    <path d="M5 8a2 2 0 0 1 2-2h11a2 2 0 0 1 2 2v5a2 2 0 0 1-2 2h-7l-4 3v-3H7a2 2 0 0 1-2-2z" stroke={red} strokeWidth="2" style={{ animation: "mm-turn 2s ease-in-out infinite" }} />
    <path d="M27 16.5a2 2 0 0 0-2-2h-6a2 2 0 0 0-2 2v3a2 2 0 0 0 2 2v3l4-3h2a2 2 0 0 0 2-2z" stroke={soft} strokeWidth="2" style={{ animation: "mm-turn 2s ease-in-out 1s infinite" }} />
  </svg>
);
const IcoVoice = ({ red, soft, s }) => (
  <svg {...VB(s)} fill="none">
    {[0, 1].map((i) => (
      <circle key={i} cx="16" cy="12" r="6" stroke={red} strokeWidth="1.6" style={{ ...ctr, animation: `mm-ring 1.8s ease-out ${i * 0.9}s infinite` }} />
    ))}
    <rect x="13" y="5" width="6" height="12" rx="3" fill={soft} />
    <path d="M10 13a6 6 0 0 0 12 0M16 19v4M12 26h8" stroke={soft} strokeWidth="2" strokeLinecap="round" fill="none" />
  </svg>
);
const IcoQuote = ({ red, soft, s }) => (
  <svg {...VB(s)} fill="none">
    <path d="M12 9c-3 1.2-5 3.8-5 7.2 0 .3 0 .6.1.8H12V9zM25 9c-3 1.2-5 3.8-5 7.2 0 .3 0 .6.1.8H25V9z" fill={red}
      style={{ ...ctr, animation: "mm-turn 2.4s ease-in-out infinite" }} />
    <path d="M7 23h18" stroke={soft} strokeWidth="1.6" strokeLinecap="round" style={{ strokeDasharray: 20, animation: "mm-draw 2.4s ease-in-out infinite" }} />
  </svg>
);
const IcoQuoteSound = ({ red, soft, s }) => (
  <svg {...VB(s)} fill="none">
    <path d="M11 8c-3 1.2-5 3.8-5 7.2 0 .3 0 .6.1.8H11V8z" fill={red} style={{ ...ctr, animation: "mm-turn 2.4s ease-in-out infinite" }} />
    {Array.from({ length: 5 }).map((_, i) => (
      <rect key={i} x={15 + i * 3} y="11" width="1.6" height="9" rx="0.8" fill={soft}
        style={{ ...ctr, animation: `mm-churn 1s ease-in-out ${i * 0.12}s infinite` }} />
    ))}
  </svg>
);

const QA_ITEMS = [
  { k: "heart", label: "Heart Sound", Icon: IcoHeart, desc: "Reason about heart sounds and cardiac-cycle timing." },
  { k: "lung", label: "Lung Sound", Icon: IcoLung, desc: "Reason about lung sounds and their coupling to the respiratory cycle." },
  { k: "cough", label: "Cough Sound", Icon: IcoCough, desc: "Reason over cough acoustic patterns and rate from sound alone." },
  { k: "speech", label: "Speech", Icon: IcoSpeech, desc: "Infer patient state and risk from clinical conversational cues." },
  { k: "spsd", label: "Speech + Sound", Icon: IcoSpeechSound, desc: "Infer patient state from speech paired with physiological sounds." },
  { k: "lf", label: "Long-Form", Icon: IcoLong, desc: "Multi-hop reasoning over long recordings (≥3 min) where early cues matter only later." },
  { k: "mt", label: "Multi-Turn", Icon: IcoMulti, desc: "3-turn QA sequences from clinical conversations, each question building on prior answers." },
  { k: "voice", label: "Voice QA", Icon: IcoVoice, desc: "Answer questions spoken related to clinical conversation inside the audio stream itself." },
  { k: "oesp", label: "Open Ended · Speech", Icon: IcoQuote, desc: "Open-ended reasoning over medical speech delivery." },
  { k: "oesd", label: "Open Ended · Speech + Sound", Icon: IcoQuoteSound, desc: "Open-ended reasoning over medical speech plus physiological sounds." },
];

// ---- custom SVG scatter (replaces recharts ScatterChart) -------------------
function ScatterPlot({ data, t }) {
  const [hover, setHover] = useState(null);
  const W = 360, H = 360, padL = 46, padR = 18, padT = 16, padB = 42;
  const pw = W - padL - padR, ph = H - padT - padB;
  const x = (v) => padL + (v / 100) * pw;
  const y = (v) => padT + (1 - v / 100) * ph;
  const ticks = [0, 25, 50, 75, 100];
  const colorFor = (lean) => lean === "speech" ? t.red : lean === "sound" ? t.sound : t.muted;
  return (
    <svg viewBox={`0 0 ${W} ${H}`} width="100%" style={{ display: "block", fontFamily: MONO, userSelect: "none" }}>
      {/* lean regions — faint tints so the dots, not the text, carry the eye */}
      <polygon points={`${x(0)},${y(100)} ${x(0)},${y(0)} ${x(100)},${y(100)}`} fill={t.red} opacity="0.06" />
      <polygon points={`${x(0)},${y(0)} ${x(100)},${y(0)} ${x(100)},${y(100)}`} fill={t.sound} opacity="0.06" />
      {/* grid */}
      {ticks.map((tk) => (
        <g key={"g" + tk}>
          <line x1={x(tk)} y1={padT} x2={x(tk)} y2={padT + ph} stroke={t.line} strokeWidth="1" opacity="0.7" />
          <line x1={padL} y1={y(tk)} x2={padL + pw} y2={y(tk)} stroke={t.line} strokeWidth="1" opacity="0.7" />
        </g>
      ))}
      {/* frame */}
      <rect x={padL} y={padT} width={pw} height={ph} fill="none" stroke={t.line} strokeWidth="1" />
      {/* diagonal parity line */}
      <line x1={x(0)} y1={y(0)} x2={x(100)} y2={y(100)} stroke={t.muted} strokeWidth="1" strokeDasharray="4 5" opacity="0.6" />
      {/* faint region labels */}
      <text x={x(4)} y={y(96)} fontSize="7" fontWeight="600" fill={t.red} opacity="0.55">SPEECH-LEANING</text>
      <text x={x(96)} y={y(7)} textAnchor="end" fontSize="7" fontWeight="600" fill={t.sound} opacity="0.55">SOUND-LEANING</text>
      {/* ticks */}
      {ticks.map((tk) => (
        <text key={"xt" + tk} x={x(tk)} y={padT + ph + 14} textAnchor="middle" fontSize="7" fontWeight="400" fill={t.muted}>{tk}</text>
      ))}
      {ticks.map((tk) => (
        <text key={"yt" + tk} x={padL - 7} y={y(tk) + 3} textAnchor="end" fontSize="7" fontWeight="400" fill={t.muted}>{tk}</text>
      ))}
      {/* axis titles */}
      <text x={padL + pw / 2} y={H - 6} textAnchor="middle" fontSize="7.5" fontWeight="600" letterSpacing="0.3" fill={t.muted}>SOUND ACCURACY →</text>
      <text transform={`translate(15 ${padT + ph / 2}) rotate(-90)`} textAnchor="middle" fontSize="7.5" fontWeight="600" letterSpacing="0.3" fill={t.muted}>SPEECH ACCURACY →</text>
      {/* points */}
      {data.map((d, i) => {
        const isH = hover === i;
        return (
          <g key={d.name} onMouseEnter={() => setHover(i)} onMouseLeave={() => setHover((h) => h === i ? null : h)} style={{ cursor: "pointer" }}>
            {isH && <circle cx={x(d.sound)} cy={y(d.speech)} r={13} fill={colorFor(d.lean)} opacity="0.16" />}
            <circle cx={x(d.sound)} cy={y(d.speech)} r={isH ? 8 : 6.5} fill={colorFor(d.lean)} stroke={t.panel} strokeWidth="2" />
            {d.flag && !isH && (
              <text x={x(d.sound) + 9} y={y(d.speech) + 3} fontSize="7.5" fontWeight="500" fill={t.soft} opacity="0.85">{d.name}</text>
            )}
          </g>
        );
      })}
      {/* hover tooltip */}
      {hover != null && (() => {
        const d = data[hover];
        const tx = Math.min(x(d.sound) + 10, W - 96), ty = Math.max(y(d.speech) - 44, padT + 2);
        return (
          <g pointerEvents="none">
            <rect x={tx} y={ty} width="88" height="40" rx="5" fill={t.panel2} stroke={t.lineHover} strokeWidth="1" />
            <text x={tx + 8} y={ty + 14} fontSize="8" fontWeight="700" fill={t.text}>{d.name}</text>
            <text x={tx + 8} y={ty + 25} fontSize="7.5" fill={t.red}>speech {d.speech}%</text>
            <text x={tx + 8} y={ty + 35} fontSize="7.5" fill={t.sound}>sound {d.sound}%</text>
          </g>
        );
      })()}
    </svg>
  );
}

// live ECG monitor — a glowing dot sweeps left→right with a fading comet trail,
// the line only showing where the glow rides (heart-rate-monitor style)
const ECG_PATH =
  "M -12 150 L 8 150 Q 18 138 28 150 L 36 150 L 40 158 L 46 104 L 52 174 L 57 150 L 70 150 Q 78 132 88 150 " +
  "L 108 150 Q 118 138 128 150 L 136 150 L 140 158 L 146 104 L 152 174 L 157 150 L 170 150 Q 178 132 188 150 " +
  "L 208 150 Q 218 138 228 150 L 236 150 L 240 158 L 246 104 L 252 174 L 257 150 L 270 150 Q 278 132 288 150 " +
  "L 308 150 Q 318 138 328 150 L 336 150 L 340 158 L 346 104 L 352 174 L 357 150 L 370 150 Q 378 132 388 150";
const ECG_DUR = "2.6s";
function HeroFigure() {
  const trail = [
    { len: 130, op: 0.08, w: 5 },
    { len: 80, op: 0.16, w: 3.6 },
    { len: 44, op: 0.4, w: 2.8 },
    { len: 18, op: 1, w: 2.6 },
  ];
  return (
    <svg viewBox="0 0 380 300" width="100%" style={{ display: "block" }}>
      <defs>
        <linearGradient id="mmfade" x1="0" y1="0" x2="1" y2="0">
          <stop offset="0" stopColor="#000" />
          <stop offset="0.12" stopColor="#fff" />
          <stop offset="0.88" stopColor="#fff" />
          <stop offset="1" stopColor="#000" />
        </linearGradient>
        <mask id="mmmask"><rect x="0" y="0" width="380" height="300" fill="url(#mmfade)" /></mask>
        <pattern id="mmgrid" width="19" height="19" patternUnits="userSpaceOnUse">
          <path d="M19 0H0V19" fill="none" stroke="rgba(255,255,255,0.08)" strokeWidth="1" />
        </pattern>
        <pattern id="mmgridlg" width="95" height="95" patternUnits="userSpaceOnUse">
          <path d="M95 0H0V95" fill="none" stroke="rgba(255,255,255,0.13)" strokeWidth="1" />
        </pattern>
        <filter id="mmdotglow" x="-300%" y="-300%" width="700%" height="700%">
          <feGaussianBlur stdDeviation="3.4" />
        </filter>
      </defs>

      <g mask="url(#mmmask)">
        {/* ECG graph paper */}
        <rect x="0" y="56" width="380" height="188" fill="url(#mmgrid)" />
        <rect x="0" y="56" width="380" height="188" fill="url(#mmgridlg)" />
        <line x1="0" y1="150" x2="380" y2="150" stroke="rgba(255,255,255,0.16)" strokeWidth="1" />

        {/* comet trail — stacked dashes share a leading edge, fading behind */}
        {trail.map((s, i) => (
          <path key={i} d={ECG_PATH} pathLength="1000" fill="none" stroke="#FFFFFF"
            strokeWidth={s.w} opacity={s.op} strokeLinecap="round" strokeLinejoin="round"
            strokeDasharray={`${s.len} 2000`}>
            <animate attributeName="stroke-dashoffset" from={s.len} to={s.len - 1000} dur={ECG_DUR} repeatCount="indefinite" />
          </path>
        ))}

        {/* glowing leading dot riding the line */}
        <g>
          <circle r="6.5" fill="#FFFFFF" opacity="0.55" filter="url(#mmdotglow)" />
          <circle r="2.8" fill="#FFFFFF" />
          <animateMotion dur={ECG_DUR} repeatCount="indefinite" path={ECG_PATH} rotate="0" />
        </g>
      </g>
    </svg>
  );
}

// ============================================================================
// breathing tab icons
function IcoExplore({ c, s = 26 }) {
  return (
    <svg viewBox="0 0 28 28" width={s} height={s} fill="none">
      <circle cx="11.5" cy="11.5" r="7.5" stroke={c} strokeWidth="2" style={{ ...ctr, animation: "mm-beat 2.4s ease-in-out infinite" }} />
      <circle cx="11.5" cy="11.5" r="7.5" stroke={c} strokeWidth="1.4" style={{ ...ctr, animation: "mm-ring 2.2s ease-out infinite" }} />
      <line x1="17" y1="17" x2="23.5" y2="23.5" stroke={c} strokeWidth="2.4" strokeLinecap="round" />
      <circle cx="11.5" cy="11.5" r="2.2" fill={c} style={{ animation: "mm-turn 1.6s ease-in-out infinite" }} />
    </svg>
  );
}
function IcoInfer({ c, s = 26 }) {
  return (
    <svg viewBox="0 0 28 28" width={s} height={s} fill="none">
      <circle cx="14" cy="14" r="11" stroke={c} strokeWidth="1.4" style={{ ...ctr, animation: "mm-ring 2s ease-out infinite" }} />
      <circle cx="14" cy="14" r="11" stroke={c} strokeWidth="1.6" opacity="0.35" />
      <path d="M11 9.5v9l7.5-4.5-7.5-4.5Z" fill={c} style={{ ...ctr, animation: "mm-beat 1.5s ease-in-out infinite" }} />
    </svg>
  );
}

// ============================================================================
function MedMosaicApp() {
  const [dark, setDark] = useState(false);
  const accent = "pink";   // single Centific brand accent (no picker)
  const [tab, setTab] = useState("explore");
  const acc = ACCENTS[accent];
  const t = makeTokens(dark, accent);
  const h = {
    bg: dark ? acc.headerDark : acc.headerLight,
    accent: "#FFFFFF", titleA: "#141210", titleB: "#FFFFFF",
    soft: "rgba(255,255,255,0.92)", muted: "rgba(255,255,255,0.74)",
    toggleBg: "rgba(255,255,255,0.14)", toggleText: "#FFFFFF", toggleLine: "rgba(255,255,255,0.30)",
  };
  const pageBg = dark
    ? `radial-gradient(720px 540px at 10% 3%, ${acc.glowDark}, transparent 58%), radial-gradient(660px 560px at 94% 84%, ${acc.glowDark}, transparent 58%), ` + t.bg
    : `radial-gradient(780px 520px at 95% 1%, ${acc.glowLight}, transparent 55%), ` + t.bg;

  const [sortKey, setSortKey] = useState("wavg");
  const [sortDir, setSortDir] = useState("desc");
  const sorted = useMemo(() => {
    const col = COLS.find((c) => c.key === sortKey);
    return [...MODELS].sort((a, b) => sortDir === "desc" ? b.v[col.i] - a.v[col.i] : a.v[col.i] - b.v[col.i]);
  }, [sortKey, sortDir]);
  const onSort = (key) => {
    if (key === sortKey) setSortDir((d) => (d === "desc" ? "asc" : "desc"));
    else { setSortKey(key); setSortDir("desc"); }
  };

  // ---- inference tab — wired to the FastAPI backend (same origin) ----------
  const API = (typeof window !== "undefined" && window.MM_BACKEND) || "";
  const [models, setModels] = useState([]);
  const [qaTypes, setQaTypes] = useState([]);
  const [im, setIm] = useState("");
  const [ic, setIc] = useState("");          // qa_type
  const [qList, setQList] = useState([]);     // questions for the chosen qa_type
  const [iq, setIq] = useState(0);            // question index (0/1)
  const [running, setRunning] = useState(false);
  const [res, setRes] = useState(null);
  useEffect(() => {
    fetch(API + "/models").then((r) => r.json()).then((d) => { setModels(d); setIm((m) => m || (d[0] && d[0].key) || ""); }).catch(() => {});
    fetch(API + "/qa_types").then((r) => r.json()).then((d) => { setQaTypes(d); setIc((c) => c || (d[0] && d[0].qa_type) || ""); }).catch(() => {});
  }, []);
  useEffect(() => {
    if (!ic) return;
    setRes(null);
    fetch(API + "/questions/" + ic).then((r) => r.json()).then((d) => { setQList(d); setIq(0); }).catch(() => setQList([]));
  }, [ic]);
  const question = qList[iq] || null;
  const audioSrc = question ? API + question.audio_url : null;
  const onCat = (k) => { setIc(k); };
  const go = async () => {
    if (!question) return;
    setRunning(true); setRes(null);
    try {
      const resp = await fetch(API + "/predict", {
        method: "POST", headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ qa_type: ic, index: iq, model: im }),
      });
      const ctype = resp.headers.get("content-type") || "";
      if (!resp.ok || !ctype.includes("application/json")) {
        const body = (await resp.text().catch(() => "")).slice(0, 200);
        throw new Error(`HTTP ${resp.status} ${resp.statusText}. ${body}`.trim() +
          " — long clips can exceed the gateway timeout; try again or pick a shorter clip.");
      }
      setRes(adaptResult(await resp.json()));
    } catch (e) {
      setRes({ reasoning: "Request failed: " + e.message, answer: "—", groundTruth: "—", correct: false, open: false, refused: true, note: null });
    }
    setRunning(false);
  };

  const vars = { "--panel": t.panel, "--line": t.line, "--lineh": t.lineHover, "--red": t.red, "--redfaint": t.redFaint, "--sh": t.shadow, "--shh": t.shadowHover };
  const wrap = { maxWidth: 1080, margin: "0 auto", padding: "0 24px" };
  const Eyebrow = ({ n, children }) => (
    <div style={{ fontFamily: MONO, fontSize: 11, letterSpacing: 1.2, textTransform: "uppercase", color: t.redDeep, marginBottom: 8, display: "flex", alignItems: "center", gap: 8 }}>
      <span style={{ width: 16, height: 1.5, background: t.red, display: "inline-block" }} />{n} <span style={{ color: t.muted }}>· {children}</span>
    </div>
  );
  const Title = ({ children }) => (
    <h2 style={{ margin: 0, fontFamily: DISPLAY, fontSize: 31, fontWeight: 600, letterSpacing: -0.4, color: t.text }}>{children}</h2>
  );

  return (
    <div style={{ background: pageBg, color: t.text, fontFamily: BODY, minHeight: "100vh", paddingBottom: 72, transition: "background .6s ease, color .5s ease", ...vars }}>
      <style>{`@import url('https://fonts.googleapis.com/css2?family=Fraunces:opsz,wght@9..144,400;9..144,500;9..144,600;9..144,700&family=Hanken+Grotesk:wght@400;500;600;700&family=JetBrains+Mono:wght@400;500;600;700&display=swap');
        @keyframes mm-spin{to{transform:rotate(360deg)}}
        @keyframes mm-bar{0%,100%{transform:scaleY(.35)}50%{transform:scaleY(1)}}
        ::selection{background:${t.red};color:#fff}
        select{outline:none}
        .mm-card{background:var(--panel);border:1px solid var(--line);border-radius:16px;box-shadow:var(--sh);
          transition:transform .3s cubic-bezier(.2,.8,.2,1),box-shadow .3s,border-color .45s ease,background-color .55s ease}
        .mm-card:hover{transform:translateY(-3px);box-shadow:var(--shh);border-color:var(--lineh)}
        /* accent/theme "breathe" — ease color swaps on structural + svg elements */
        section th,section td,thead th{transition:background-color .55s ease,color .55s ease,border-color .55s ease}
        svg text,svg circle,svg line,svg rect,svg path,svg polygon{transition:fill .55s ease,stroke .55s ease}
        .mm-reveal{opacity:0;transform:translateY(20px);transition:opacity .6s ease,transform .6s cubic-bezier(.2,.8,.2,1)}
        .mm-reveal.in{opacity:1;transform:none}
        .mm-btn{transition:transform .15s ease,filter .15s ease,background .2s}
        .mm-btn:hover:not(:disabled){filter:brightness(1.08);transform:translateY(-1px)}
        .mm-btn:active:not(:disabled){transform:translateY(0)}
        .mm-th{transition:color .15s,background .15s}
        .mm-th:hover{color:var(--red)}
        .mm-bar{transform-origin:center;animation:mm-bar 1.5s ease-in-out infinite}
        .mm-tile{transition:transform .2s ease,border-color .2s,box-shadow .2s}
        .mm-tile:hover{transform:translateY(-2px);border-color:var(--red);box-shadow:var(--sh)}
        @keyframes mm-beat{0%,100%{transform:scale(1)}28%{transform:scale(1.15)}42%{transform:scale(1)}}
        @keyframes mm-breathe{0%,100%{transform:scaleY(.9)}50%{transform:scaleY(1.07)}}
        @keyframes mm-blink{0%,75%,100%{opacity:.25}38%{opacity:1}}
        @keyframes mm-burst{0%{opacity:0;transform:scale(.55)}35%{opacity:.9}100%{opacity:0;transform:scale(1.35)}}
        @keyframes mm-ring{0%{opacity:.7;transform:scale(.55)}100%{opacity:0;transform:scale(1.6)}}
        @keyframes mm-churn{0%,100%{transform:scaleY(.4)}50%{transform:scaleY(1)}}
        @keyframes mm-draw{0%{stroke-dashoffset:64}55%{stroke-dashoffset:0}100%{stroke-dashoffset:0;opacity:.5}}
        @keyframes mm-turn{0%,100%{opacity:.3}50%{opacity:1}}
        @media (prefers-reduced-motion: reduce){*{animation:none!important;transition:none!important}.mm-reveal{opacity:1;transform:none}}
      `}</style>

      {/* ---------- header ---------- */}
      <header style={{ position: "relative", borderBottom: "none", background: h.bg, transition: "background .6s ease" }}>
        <div style={{ ...wrap, paddingTop: 22, paddingBottom: 42 }}>
          <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center" }}>
            <div style={{ display: "flex", alignItems: "center", gap: 2.5, height: 26 }}>
              {Array.from({ length: 26 }).map((_, i) => (
                <span key={i} className="mm-bar" style={{ width: 2.5, height: 6 + Math.abs(Math.sin(i * 0.7)) * 20, background: h.accent, borderRadius: 2, display: "block", animationDelay: (i * 0.055) + "s", opacity: 0.9, boxShadow: `0 0 5px ${h.accent}55` }} />
              ))}
            </div>
            <div style={{ display: "flex", alignItems: "center", gap: 8 }}>
              <button onClick={() => setDark((d) => !d)} aria-label="Toggle theme" className="mm-btn"
                style={{ display: "flex", alignItems: "center", gap: 7, cursor: "pointer", background: h.toggleBg, color: h.toggleText, border: `1px solid ${h.toggleLine}`, borderRadius: 20, padding: "6px 12px", fontFamily: MONO, fontSize: 11 }}>
                {dark ? <Ico.sun s={15} /> : <Ico.moon s={15} />}{dark ? "Light" : "Dark"}
              </button>
            </div>
          </div>

          <div style={{ display: "grid", gridTemplateColumns: "minmax(0,1fr) minmax(280px,360px)", gap: 36, alignItems: "center", marginTop: 26 }}>
            <Reveal>
              <h1 style={{ margin: 0, fontFamily: DISPLAY, fontSize: 74, lineHeight: 0.97, fontWeight: 600, letterSpacing: -2.4, color: h.titleA, transition: "none", transform: "translateZ(0)", willChange: "transform", backfaceVisibility: "hidden" }}>
                Med<span style={{ fontStyle: "italic", color: h.titleB }}>Mosaic</span>
              </h1>
              <p style={{ margin: "20px 0 0", fontSize: 16.5, lineHeight: 1.62, color: h.soft, textAlign: "justify" }}>
                MedMosaic is a benchmark for medical audio reasoning. It brings together real physiological
                recordings, synthetic clinical speech with realistic artifacts, and genuine doctor-patient
                conversations, then asks models to answer questions that range from identifying a single sound
                to following a case across an entire consultation. The aim is to test whether audio and
                multimodal models can use the cues a transcript loses - not just what was said, but how it sounded.
              </p>
            </Reveal>
            <Reveal><HeroFigure /></Reveal>
          </div>

          <Reveal style={{ marginTop: 30 }}>
            <div style={{ fontFamily: MONO, fontSize: 10, letterSpacing: 0.8, textTransform: "uppercase", color: h.muted, marginBottom: 11 }}>What it tests · 10 QA types</div>
            <div style={{ display: "grid", gridTemplateColumns: "repeat(5, 1fr)", gap: 10 }}>
              {QA_ITEMS.map(({ k, label, Icon, desc }) => (
                <div key={k} className="mm-tile" style={{ display: "flex", alignItems: "flex-start", gap: 11, padding: "12px 13px", background: "#FFFFFF", border: "1px solid rgba(0,0,0,0.07)", borderRadius: 11, boxShadow: "0 2px 8px -4px rgba(0,0,0,0.25)" }}>
                  <span style={{ flexShrink: 0, lineHeight: 0, width: 36, height: 36, borderRadius: 9, background: acc.chip, display: "flex", alignItems: "center", justifyContent: "center" }}><Icon red={acc.icon} soft="#191512" s={22} /></span>
                  <span style={{ minWidth: 0 }}>
                    <span style={{ display: "block", fontFamily: MONO, fontSize: 12, fontWeight: 700, color: "#191512", lineHeight: 1.2 }}>{label}</span>
                    <span style={{ display: "block", fontFamily: BODY, fontSize: 11, color: "#6E6760", lineHeight: 1.35, marginTop: 3 }}>{desc}</span>
                  </span>
                </div>
              ))}
            </div>
          </Reveal>
        </div>
      </header>

      {/* ---------- tab bar (sticky) ---------- */}
      <div style={{ position: "sticky", top: 0, zIndex: 20, background: dark ? "rgba(14,12,11,0.82)" : "rgba(252,251,250,0.82)", backdropFilter: "blur(10px)", WebkitBackdropFilter: "blur(10px)", borderBottom: `1px solid ${t.line}`, transition: "background .5s ease, border-color .5s ease" }}>
        <div style={{ ...wrap, display: "flex", gap: 6 }}>
          {[
            { key: "explore", label: "Explore", sub: "leaderboard · failure modes & analysis", Icon: IcoExplore },
            { key: "infer", label: "Run inference", sub: "play a clip · query a model", Icon: IcoInfer },
          ].map(({ key, label, sub, Icon }) => {
            const on = tab === key;
            return (
              <button key={key} onClick={() => setTab(key)} className="mm-btn"
                style={{ display: "flex", alignItems: "center", gap: 11, cursor: "pointer", background: "transparent", border: "none", borderBottom: `2.5px solid ${on ? t.red : "transparent"}`, padding: "15px 18px 13px", margin: 0 }}>
                <span style={{ flexShrink: 0, lineHeight: 0, width: 38, height: 38, borderRadius: 10, background: on ? t.redFaint : "transparent", display: "flex", alignItems: "center", justifyContent: "center", transition: "background .4s ease" }}>
                  <Icon c={on ? t.red : t.muted} s={24} />
                </span>
                <span style={{ textAlign: "left" }}>
                  <span style={{ display: "block", fontFamily: DISPLAY, fontSize: 17, fontWeight: 600, letterSpacing: -0.2, color: on ? t.text : t.soft, transition: "color .4s ease" }}>{label}</span>
                  <span style={{ display: "block", fontFamily: MONO, fontSize: 10, color: t.muted, marginTop: 1 }}>{sub}</span>
                </span>
              </button>
            );
          })}
        </div>
      </div>

      {tab === "explore" && (<React.Fragment>
      {/* ---------- leaderboard ---------- */}
      <section style={{ ...wrap, paddingTop: 50 }}>
        <Reveal>
          <Eyebrow n="01">Results</Eyebrow>
          <Title>The leaderboard</Title>
          <p style={{ margin: "10px 0 18px", fontSize: 14.5, color: t.muted, maxWidth: 620 }}>
            Every score from the paper, in one matrix. Click a column header to sort by it - click again to flip the
            direction. The active column is tinted, and the best value in each column is marked.
          </p>
          <div style={{ overflowX: "auto", border: `1px solid ${t.line}`, borderRadius: 16, boxShadow: t.shadow, background: t.panel }}>
            <table style={{ borderCollapse: "collapse", width: "100%", minWidth: 880, fontFamily: MONO }}>
              <thead>
                <tr>
                  <th style={{ position: "sticky", left: 0, zIndex: 2, background: t.panel2, textAlign: "left", padding: "12px 14px", fontSize: 11, color: t.muted, fontWeight: 600, letterSpacing: 0.5, borderBottom: `1px solid ${t.line}` }}>MODEL</th>
                  {COLS.map((c) => {
                    const active = c.key === sortKey;
                    return (
                      <th key={c.key} title={c.full} onClick={() => onSort(c.key)} className="mm-th"
                        style={{ cursor: "pointer", padding: "12px 10px", fontSize: 11, fontWeight: 600, whiteSpace: "nowrap", borderBottom: `1px solid ${t.line}`, color: active ? t.red : t.soft, background: active ? t.redFaint : t.panel2, userSelect: "none" }}>
                        <span style={{ display: "inline-flex", alignItems: "center" }}>{c.code}<SortGlyph state={active ? sortDir : "none"} t={t} /></span>
                      </th>
                    );
                  })}
                </tr>
              </thead>
              <tbody>
                {sorted.map((m, r) => (
                  <tr key={m.name} style={{ background: r % 2 ? t.panel : t.bg }}>
                    <td style={{ position: "sticky", left: 0, zIndex: 1, background: r % 2 ? t.panel : t.bg, padding: "9px 14px", fontFamily: BODY, fontSize: 13, fontWeight: 600, color: t.text, whiteSpace: "nowrap", borderBottom: `1px solid ${t.line}` }}>{m.name}</td>
                    {COLS.map((c) => {
                      const val = m.v[c.i]; const best = val === colMax[COLS.indexOf(c)]; const active = c.key === sortKey;
                      return (
                        <td key={c.key} style={{ textAlign: "center", padding: "9px 10px", fontSize: 12.5, color: best ? t.red : t.soft, fontWeight: best ? 700 : 400, background: active ? t.redFaint : "transparent", borderBottom: `1px solid ${t.line}` }}>
                          {val.toFixed(1)}{best && <span style={{ color: t.red }}>•</span>}
                        </td>
                      );
                    })}
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
          <div style={{ marginTop: 10, display: "flex", flexWrap: "wrap", gap: "4px 16px", fontFamily: MONO, fontSize: 10.5, color: t.muted }}>
            {COLS.filter((c) => c.key !== "wavg").map((c) => (<span key={c.key}><b style={{ color: t.soft }}>{c.code}</b> {c.full.replace("MCQ · ", "")}</span>))}
          </div>
        </Reveal>
      </section>

      {/* ---------- failure modes analysis (modality + failure modes) ---------- */}
      <section style={{ ...wrap, paddingTop: 58 }}>
        <Reveal>
          <Eyebrow n="02">Failure Modes &amp; It's Analysis</Eyebrow>

          {/* subsection 1 — modality scatter */}
          <div style={{ marginTop: 14 }}><Title>Speech skill v/s sound skill</Title></div>
          <div style={{ marginTop: 14, display: "grid", gridTemplateColumns: "minmax(0,1fr) 320px", gap: 24, alignItems: "center" }}>
            {/* square plot */}
            <div className="mm-card" style={{ padding: "16px 12px 8px", background: t.panel2 }}>
              <ScatterPlot data={scatterData} t={t} />
            </div>

            {/* side matter */}
            <div>
              <p style={{ margin: 0, fontSize: 14, lineHeight: 1.6, color: t.soft }}>
                Each model is placed by how well it reads pure physiological <span style={{ color: t.sound }}>sound</span> (heart,
                lung, cough) against how well it reads <span style={{ color: t.red }}>speech</span> (Speech, Long-Form, Multi-Turn,
                Voice QA). Both axes are weighted by the number of QA pairs in each category - the same construction as the
                paper's Figure 4. The mixed Speech+Sound and open-ended types sit out, since they belong to both sides.
              </p>

              <div style={{ marginTop: 16, padding: "13px 15px", background: t.panel2, border: `1px solid ${t.line}`, borderRadius: 12 }}>
                <div style={{ fontFamily: MONO, fontSize: 10.5, letterSpacing: 0.6, textTransform: "uppercase", color: t.muted, marginBottom: 8 }}>How to read it</div>
                <div style={{ fontSize: 13, lineHeight: 1.65, color: t.soft }}>
                  On the dashed line, a model is equally good at both. Above it leans <span style={{ color: t.red }}>speech</span>;
                  below it leans <span style={{ color: t.sound }}>sound</span>.
                </div>
              </div>

              <div style={{ marginTop: 14, display: "flex", flexDirection: "column", gap: 11 }}>
                {[
                  ["GPT-4o-Audio", "top-left - strong on speech, almost blind to physiological sound.", t.red],
                  ["Audio-Flamingo-3", "bottom - the mirror image: reads sound, lost on dialogue.", t.sound],
                  ["Gemini 2.5 Pro / Flash", "near the line - the most balanced of the set.", t.muted],
                ].map(([n, d, c]) => (
                  <div key={n} style={{ display: "flex", gap: 10 }}>
                    <span style={{ width: 8, height: 8, borderRadius: "50%", background: c, marginTop: 6, flexShrink: 0 }} />
                    <div style={{ fontSize: 13, lineHeight: 1.5, color: t.soft }}>
                      <b style={{ color: t.text, fontFamily: MONO, fontSize: 11.5 }}>{n}</b> - {d}
                    </div>
                  </div>
                ))}
              </div>

              <div style={{ marginTop: 16, display: "flex", gap: 16, fontFamily: MONO, fontSize: 11, color: t.muted, flexWrap: "wrap" }}>
                <Legend c={t.red} label="speech-leaning" />
                <Legend c={t.sound} label="sound-leaning" />
                <Legend c={t.muted} label="balanced" />
              </div>
            </div>
          </div>

          {/* subsection 2 — three ways the models fall short */}
          <div style={{ marginTop: 48 }}><Title>Three ways the models fall short</Title></div>
          <div style={{ marginTop: 18, display: "flex", flexDirection: "column", gap: 14 }}>
            {[
              { kick: "Modality refusal", head: "It won't listen to a heartbeat",
                body: "GPT-4o-Audio is speech-biased to the point of rejecting physiological waveforms outright - 1,729 of 9,729 heart clips, 672 of 3,884 cough clips, 87 of 585 lung clips. What it does answer collapses to single digits.",
                stat: "2–4%", statLabel: "on heart · lung · cough", c: t.red },
              { kick: "Pretraining domain mismatch", head: "Fluent in audiobooks, lost in the clinic",
                body: "Audio-Flamingo-3 learns from read speech, music and environmental sound, with no doctor–patient dialogue in the mix. Faced with a real consultation it has almost nothing to lean on, and long-form reasoning falls apart.",
                stat: "8.1%", statLabel: "on Long-Form speech", c: t.sound },
              { kick: "In-stream instruction grounding", head: "When the question hides inside the audio",
                body: "Voice QA puts the question itself into the waveform after the conversation. Models must segment the spoken prompt from the dialogue and hold both - and several never recover, landing below the floor of every other category.",
                stat: "<10%", statLabel: "for several models on Voice QA", c: t.muted },
            ].map((card) => (
              <div key={card.head} className="mm-card" style={{ display: "flex", alignItems: "stretch", overflow: "hidden" }}>
                <div style={{ width: 4, background: card.c, flexShrink: 0 }} />
                <div style={{ flex: 1, padding: "20px 24px" }}>
                  <div style={{ fontFamily: MONO, fontSize: 11, letterSpacing: 0.8, textTransform: "uppercase", color: t.muted, marginBottom: 6 }}>{card.kick}</div>
                  <div style={{ fontFamily: DISPLAY, fontSize: 23, fontWeight: 600, color: t.text, marginBottom: 8, letterSpacing: -0.3 }}>{card.head}</div>
                  <div style={{ fontSize: 14, lineHeight: 1.6, color: t.soft, maxWidth: 680 }}>{card.body}</div>
                </div>
                <div style={{ width: 168, flexShrink: 0, borderLeft: `1px solid ${t.line}`, display: "flex", flexDirection: "column", alignItems: "center", justifyContent: "center", padding: 16, background: t.panel2 }}>
                  <div style={{ fontFamily: DISPLAY, fontSize: 39, fontWeight: 600, color: card.c }}>{card.stat}</div>
                  <div style={{ fontFamily: MONO, fontSize: 10, color: t.muted, textAlign: "center", marginTop: 4, lineHeight: 1.4 }}>{card.statLabel}</div>
                </div>
              </div>
            ))}
          </div>
        </Reveal>
      </section>
      </React.Fragment>)}

      {tab === "infer" && (
      <section style={{ ...wrap, paddingTop: 40 }}>
        <Reveal>
          <Eyebrow n="04">Demo</Eyebrow>
          <Title>Run a question yourself</Title>
          <p style={{ margin: "10px 0 18px", fontSize: 14.5, color: t.muted, maxWidth: 640 }}>
            Choose a model and a QA type - a question loads automatically, and you can swap it. Play the clip, then run:
            you'll see the model's reasoning, its answer, and how it scores against the ground truth.
            <span style={{ color: t.redDeep }}> Live - runs the selected model on the chosen clip.</span>
          </p>

          <div className="mm-card" style={{ padding: 22 }}>
            <div style={{ display: "grid", gridTemplateColumns: "1fr 1fr", gap: 14, marginBottom: 14 }}>
              <Field t={t} label="Model"><Select t={t} value={im} onChange={(v) => { setIm(v); setRes(null); }} options={models.map((m) => m.key)} /></Field>
              <Field t={t} label="QA type"><Select t={t} value={ic} onChange={onCat} options={qaTypes.map((x) => ({ value: x.qa_type, label: x.qa_type + " · " + x.task }))} /></Field>
            </div>
            <Field t={t} label="Question (auto-loaded · switch if you like)">
              <div style={{ display: "flex", flexDirection: "column", gap: 8 }}>
                {qList.map((q, i) => {
                  const on = i === iq;
                  const txt = q.question || mtText(q);
                  return (
                    <button key={q.id || i} onClick={() => { setIq(i); setRes(null); }} className="mm-btn"
                      style={{ width: "100%", textAlign: "left", cursor: "pointer", display: "flex", gap: 10, alignItems: "baseline",
                        background: on ? t.redFaint : t.panel2, border: `1px solid ${on ? t.red : t.line}`, borderRadius: 10,
                        padding: "10px 13px", fontFamily: BODY, fontSize: 13.5, lineHeight: 1.5, color: on ? t.text : t.soft }}>
                      <span style={{ fontFamily: MONO, fontSize: 12, fontWeight: 700, color: on ? t.red : t.muted, flexShrink: 0 }}>{i + 1}</span>
                      <span style={{ whiteSpace: "pre-wrap" }}>{txt}</span>
                    </button>
                  );
                })}
              </div>
            </Field>

            {question && (
              <div style={{ marginTop: 14, padding: "16px 18px", background: t.panel2, border: `1px solid ${t.line}`, borderRadius: 12 }}>
                <div style={{ fontFamily: MONO, fontSize: 10.5, letterSpacing: 0.6, textTransform: "uppercase", color: t.muted, marginBottom: 8 }}>Audio</div>
                <AudioPlayer key={question.id} src={audioSrc} t={t} />
                <div style={{ fontFamily: MONO, fontSize: 10.5, color: t.muted, marginTop: 6 }}>Real clip from the staged MedMosaic sample · id {question.id}</div>
                <div style={{ fontFamily: MONO, fontSize: 10.5, letterSpacing: 0.6, textTransform: "uppercase", color: t.muted, margin: "16px 0 8px" }}>
                  Question{question.task === "voice_qa" && " · spoken inside the audio"}{question.task === "open_ended" && " · open-ended"}{question.task === "multi_turn" && " · multi-turn"}
                </div>
                <div style={{ fontSize: 15.5, lineHeight: 1.55, color: t.text, fontWeight: 500, whiteSpace: "pre-wrap" }}>{question.question || mtText(question)}</div>
                {question.options && question.options.length > 0 && (
                  <div style={{ marginTop: 14, display: "flex", flexDirection: "column", gap: 7 }}>
                    {question.options.map((o, i) => (
                      <div key={i} style={{ display: "flex", gap: 10, alignItems: "baseline", fontSize: 13.5, lineHeight: 1.45, color: t.soft }}>
                        <span>{o}</span>
                      </div>
                    ))}
                  </div>
                )}
              </div>
            )}

            <button onClick={go} disabled={running} className="mm-btn"
              style={{ marginTop: 16, cursor: running ? "default" : "pointer", width: "100%", padding: "13px 0", borderRadius: 11, border: "none", fontFamily: MONO, fontWeight: 700, fontSize: 13, letterSpacing: 0.4, color: "#fff", background: running ? t.muted : t.red, boxShadow: running ? "none" : `0 8px 24px -8px ${t.red}`, display: "flex", alignItems: "center", justifyContent: "center", gap: 8 }}>
              {running ? <><Spinner /> Running…</> : <><Ico.play s={15} /> Run inference</>}
            </button>

            {res && !running && (
              <div style={{ marginTop: 18 }}>
                <Block t={t} label="Model reasoning">
                  <pre style={{ margin: 0, whiteSpace: "pre-wrap", fontFamily: MONO, fontSize: 12.5, lineHeight: 1.65, color: t.soft }}>{res.reasoning}</pre>
                </Block>
                <div style={{ display: "grid", gridTemplateColumns: "1fr 1fr", gap: 12, marginTop: 12, alignItems: "start" }}>
                  <Block t={t} label="Model answer"><div style={res.open ? { fontFamily: BODY, fontSize: 14, lineHeight: 1.6, color: dark ? "#7AA7F2" : "#2563EB", whiteSpace: "pre-wrap" } : { fontFamily: MONO, fontSize: 22, fontWeight: 700, color: dark ? "#7AA7F2" : "#2563EB" }}>{res.answer}</div></Block>
                  <Block t={t} label="Ground truth"><div style={res.open ? { fontFamily: BODY, fontSize: 14, lineHeight: 1.6, color: t.good, whiteSpace: "pre-wrap" } : { fontFamily: MONO, fontSize: 22, fontWeight: 700, color: t.good }}>{res.groundTruth}</div></Block>
                </div>
                <div style={{ marginTop: 12, padding: "13px 16px", borderRadius: 12, border: `1px solid ${t.line}`,
                  background: res.correct === true ? t.goodBg : res.correct === false ? t.badBg : t.panel2 }}>
                  {res.open
                    ? <span style={{ fontFamily: MONO, fontSize: 13, color: t.text }}>LLM-judge score: <b style={{ color: t.red }}>{res.score}</b> / 1.0</span>
                    : res.refused
                      ? <span style={{ fontFamily: MONO, fontSize: 13, color: t.bad, fontWeight: 700 }}>✗ Refused — no answer produced</span>
                      : <span style={{ fontFamily: MONO, fontSize: 13, fontWeight: 700, color: res.correct ? t.good : t.bad }}>{res.correct ? "✓ Correct" : "✗ Incorrect"}</span>}
                  {res.note && <div style={{ marginTop: 6, fontSize: 12, color: t.muted, lineHeight: 1.5 }}>{res.note}</div>}
                </div>
              </div>
            )}
          </div>
        </Reveal>
      </section>
      )}

      <footer style={{ ...wrap, paddingTop: 46, fontFamily: MONO, fontSize: 11, color: t.muted }}>
        MedMosaic · Centific Global
      </footer>
    </div>
  );
}

// ---- small components ------------------------------------------------------
function Legend({ c, label }) {
  return <span style={{ display: "inline-flex", alignItems: "center", gap: 6 }}><span style={{ width: 9, height: 9, borderRadius: "50%", background: c }} />{label}</span>;
}
function Field({ t, label, children }) {
  return <label style={{ display: "block" }}>
    <div style={{ fontFamily: MONO, fontSize: 10.5, letterSpacing: 0.5, textTransform: "uppercase", color: t.muted, marginBottom: 6 }}>{label}</div>{children}</label>;
}
function Select({ t, value, onChange, options }) {
  const norm = options.map((o) => typeof o === "string" ? { value: o, label: o } : o);
  return <select value={value} onChange={(e) => onChange(e.target.value)}
    style={{ width: "100%", appearance: "none", cursor: "pointer", background: t.panel2, color: t.text, border: `1px solid ${t.line}`, borderRadius: 10, padding: "10px 13px", fontFamily: MONO, fontSize: 12.5 }}>
    {norm.map((o) => <option key={o.value} value={o.value} style={{ background: t.panel2, color: t.text }}>{o.label}</option>)}
  </select>;
}
function Block({ t, label, children }) {
  return <div style={{ background: t.panel2, border: `1px solid ${t.line}`, borderRadius: 12, padding: "13px 15px" }}>
    <div style={{ fontFamily: MONO, fontSize: 10.5, letterSpacing: 0.5, textTransform: "uppercase", color: t.muted, marginBottom: 8 }}>{label}</div>{children}</div>;
}
function Spinner() {
  return <span style={{ width: 14, height: 14, borderRadius: "50%", border: "2px solid rgba(255,255,255,0.45)", borderTopColor: "transparent", display: "inline-block", animation: "mm-spin .7s linear infinite" }} />;
}
function PlayI() { return <svg viewBox="0 0 24 24" width="14" height="14" fill="currentColor"><path d="M8 5.5v13l10-6.5-10-6.5Z" /></svg>; }
function PauseI() { return <svg viewBox="0 0 24 24" width="14" height="14" fill="currentColor"><rect x="6.5" y="5.5" width="3.5" height="13" rx="1" /><rect x="14" y="5.5" width="3.5" height="13" rx="1" /></svg>; }

function AudioPlayer({ src, t }) {
  const ref = useRef(null);
  const [playing, setPlaying] = useState(false);
  const [cur, setCur] = useState(0);
  const [dur, setDur] = useState(0);
  useEffect(() => { setPlaying(false); setCur(0); setDur(0); const a = ref.current; if (a) { a.pause(); a.currentTime = 0; } }, [src]);
  const amps = useMemo(() => {
    let s = 0; for (let i = 0; i < src.length; i++) s = (s * 31 + src.charCodeAt(i)) >>> 0;
    const rng = () => { s = (s * 1664525 + 1013904223) >>> 0; return s / 4294967296; };
    return Array.from({ length: 76 }, (_, i) => {
      const env = Math.sin((i / 75) * Math.PI);          // taper the ends
      return 0.16 + (0.25 + 0.75 * rng()) * (0.45 + 0.55 * env);
    });
  }, [src]);
  const frac = dur ? cur / dur : 0;
  const fmt = (x) => { if (!x || isNaN(x)) return "0:00"; const m = Math.floor(x / 60), ss = Math.floor(x % 60); return `${m}:${ss < 10 ? "0" : ""}${ss}`; };
  const toggle = () => { const a = ref.current; if (!a) return; if (a.paused) { a.play(); setPlaying(true); } else { a.pause(); setPlaying(false); } };
  const seek = (e) => { const a = ref.current; if (!a || !dur) return; const r = e.currentTarget.getBoundingClientRect(); const f = Math.min(1, Math.max(0, (e.clientX - r.left) / r.width)); a.currentTime = f * dur; setCur(f * dur); };
  return (
    <div style={{ display: "flex", alignItems: "center", gap: 14, padding: "12px 14px", borderRadius: 12, border: `1px solid ${t.line}`,
      background: t.panel, backgroundImage: `radial-gradient(${t.line} 0.8px, transparent 0.8px)`, backgroundSize: "13px 13px" }}>
      <audio ref={ref} src={src} preload="metadata" onTimeUpdate={(e) => setCur(e.target.currentTime)} onLoadedMetadata={(e) => setDur(e.target.duration)} onEnded={() => { setPlaying(false); setCur(0); }} />
      <button onClick={toggle} aria-label={playing ? "Pause" : "Play"} className="mm-btn"
        style={{ width: 34, height: 34, flexShrink: 0, borderRadius: "50%", cursor: "pointer", background: "transparent",
          border: `1.5px solid ${t.red}`, color: t.red, display: "flex", alignItems: "center", justifyContent: "center" }}>
        {playing ? <PauseI /> : <PlayI />}
      </button>
      <div onClick={seek} style={{ flex: 1, height: 44, display: "flex", alignItems: "center", gap: 2, cursor: "pointer" }}>
        {amps.map((a, i) => {
          const on = i / amps.length <= frac;
          return <span key={i} style={{ flex: 1, height: `${a * 100}%`, minHeight: 2, borderRadius: 2,
            background: on ? t.red : t.line, opacity: on ? 1 : 0.55,
            boxShadow: on ? `0 0 7px ${t.red}, 0 0 2px ${t.red}` : "none", transition: "background .08s, opacity .08s, box-shadow .08s" }} />;
        })}
      </div>
      <span style={{ fontFamily: MONO, fontSize: 11, color: t.muted, flexShrink: 0, minWidth: 76, textAlign: "right" }}>{fmt(cur)} / {fmt(dur)}</span>
    </div>
  );
}

window.MedMosaicApp = MedMosaicApp;
