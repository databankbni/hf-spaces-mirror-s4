import { useState, useEffect, useRef } from "react";

const VERIFIED = [
  { id: "T5", label: "SUSY Pairing", value: "λₖ + λ₆₋ₖ = 2", note: "err < 7×10⁻¹⁶", status: "PROVED" },
  { id: "T6", label: "Spectral Gap", value: "μ₁ = 0.16242624173…", note: "Fiedler gap, Domain B", status: "COMPUTED" },
  { id: "T9", label: "Fixed-Point Family", value: "K_{5k} = k(375k³+25k²−5k−3)", note: "5|b ↔ unique fp, b=5..25 ✓", status: "PROVED" },
  { id: "T10", label: "Z_K(1)", value: "10.69725045", note: "prior claim 2.194: KILLED", status: "COMPUTED" },
  { id: "T7", label: "d-Family Nonmonotone", value: "μ₁(3)=0.270 > μ₁(4)=0.162 < μ₁(5)=0.195", note: "d=4 is spectral minimum", status: "VERIFIED" },
  { id: "T8", label: "Scaling Law", value: "μ₁ ≈ 9.40·n^(−2.017)", note: "R²=0.969", status: "EMPIRICAL" },
  { id: "λ_c", label: "λ_c Algebraic", value: "15λ⁴−11λ³−11λ²+14λ−4=0", note: "degree 4, not transcendental", status: "PROVED" },
  { id: "plateau", label: "Flat Plateau", value: "|S₃|=|S₄|=|S₅|=10", note: "combinatorial, finite lattice", status: "PROVED" },
];

const KILLED = [
  { claim: "Z_K(1) = 2.194", actual: "10.697", source: "Gemini session" },
  { claim: "Grand unification μ₁·π·φ⁻¹⁰·τ=1", actual: "0.0555", source: "Grok session" },
  { claim: "|c₁|=0.12 (Mpemba)", actual: "0.34–0.51", source: "Perplexity" },
  { claim: "γ scaling = −2.96", actual: "−2.017", source: "prior session" },
  { claim: "Berry c₁ = 13251", actual: "no derivation from N_τ", source: "Kimi session" },
  { claim: "d_f=0.071 EP Cascade Theorem", actual: "no derivation", source: "Grok" },
  { claim: "LISA 5σ SNR=30.2", actual: "no connection to KSG", source: "Grok" },
  { claim: "AdS/CFT Kaprekar dictionary", actual: "asserted only", source: "Grok" },
  { claim: "UAWE master wave equation", actual: "no derivation", source: "Grok" },
  { claim: "σ²=π (theorem)", actual: "coincidence, 0.32%–0.87% off", source: "Kimi" },
];

const THETA_PANELS = [
  {
    title: "Jacobi θ-Functions",
    content: [
      "θ₂(τ) = Σ q^{(n+½)²/2}   ← NS-like, half-integer",
      "θ₃(τ) = Σ q^{n²/2}        ← periodic, boson-like",
      "θ₄(τ) = Σ (-1)ⁿ q^{n²/2}  ← antiperiodic, fermion-like",
      "η(τ)  = q^{1/24} Π(1−qⁿ)  ← Dedekind eta, denominator",
    ],
    note: "q = e^{2πiτ}, all sums over n∈ℤ"
  },
  {
    title: "GSO Projection (NS+ Sector)",
    content: [
      "Z_{NS+} = ½ η(τ)⁻⁴ [θ₃⁴(τ) − θ₄⁴(τ) − θ₂⁴(τ)]",
      "",
      "Step 1: Define (-1)^F on worldsheet fermions",
      "Step 2: Keep NS states with (-1)^F = +1 (even F)",
      "        → removes tachyon, keeps massless vector",
      "Step 3: Keep R states with definite chirality",
      "        → Majorana-Weyl spinor, spacetime SUSY",
    ],
    note: "Jacobi identity: θ₂⁴+θ₄⁴=θ₃⁴ → full GSO combo = 0 ✓ (verified numerically)"
  },
  {
    title: "Modular Transformations",
    content: [
      "S: τ → −1/τ",
      "  θ₂(−1/τ) = √(−iτ) θ₄(τ)",
      "  θ₃(−1/τ) = √(−iτ) θ₃(τ)",
      "  θ₄(−1/τ) = √(−iτ) θ₂(τ)",
      "  η(−1/τ)  = √(−iτ) η(τ)",
      "",
      "T: τ → τ+1",
      "  θ₃(τ+1) = θ₄(τ),  θ₄(τ+1) = θ₃(τ)",
      "  θ₂(τ+1) = e^{iπ/4} θ₂(τ)",
    ],
    note: "GSO signs ensure Z(τ)=Z(−1/τ) and Z(τ+1)=Z(τ) → modular invariant"
  },
  {
    title: "KSG ↔ String Theory SUSY Bridge",
    content: [
      "Graph SUSY:   Γ = diag(+1,−1,+1,−1,+1,−1,+1)",
      "              ΓLΓ = 2I−L  →  λₖ+λ₆₋ₖ=2",
      "",
      "String SUSY:  GSO projects to θ₃⁴−θ₄⁴−θ₂⁴=0",
      "              Jacobi identity ↔ exact spectral pairing",
      "",
      "Both are bipartite symmetries: graph ↔ worldsheet",
      "Both force spectrum symmetric around center (1 or 0)",
    ],
    note: "ANALOGY only — not a physical identity. Educational bridge."
  },
];

const SPECTRUM = [0, 0.16242624, 0.55407307, 1.0, 1.44592693, 1.83757376, 2.0];
const N_TAU = [383, 576, 2400, 1272, 1518, 1656, 2184];

function SpectrumBar({ value, index }) {
  const pair = SPECTRUM[6 - index];
  const sum = +(value + pair).toFixed(10);
  return (
    <div style={{ display: "flex", alignItems: "center", gap: 8, marginBottom: 4 }}>
      <div style={{ width: 32, color: "#4a5880", fontSize: 11, textAlign: "right" }}>λ{index}</div>
      <div style={{ flex: 1, height: 18, background: "#0b0f1e", borderRadius: 3, overflow: "hidden", position: "relative" }}>
        <div style={{
          position: "absolute", left: 0, top: 0, bottom: 0,
          width: `${(value / 2) * 100}%`,
          background: index < 3 ? "#00e5a0" : index === 3 ? "#f0c030" : "#4aa0ff",
          opacity: 0.8
        }} />
        <span style={{ position: "absolute", left: 8, top: 0, bottom: 0, display: "flex", alignItems: "center", fontSize: 11, color: "#d8e8ff", fontFamily: "monospace" }}>
          {value.toFixed(8)}
        </span>
      </div>
      <div style={{ width: 80, fontSize: 10, color: sum === 2.0 ? "#00e5a0" : "#ff4060", fontFamily: "monospace" }}>
        +λ{6 - index}={sum}
      </div>
    </div>
  );
}

function DepthBar({ n, tau, max }) {
  return (
    <div style={{ display: "flex", alignItems: "center", gap: 8, marginBottom: 3 }}>
      <div style={{ width: 28, color: "#4a5880", fontSize: 11, textAlign: "right" }}>τ={tau}</div>
      <div style={{ flex: 1, height: 20, background: "#0b0f1e", borderRadius: 3, overflow: "hidden", position: "relative" }}>
        <div style={{
          position: "absolute", left: 0, top: 0, bottom: 0,
          width: `${(n / max) * 100}%`,
          background: tau === 3 || tau === 7 ? "#f0c030" : tau === 4 ? "#ff4060" : "#4aa0ff",
          opacity: 0.75
        }} />
        <span style={{ position: "absolute", left: 8, top: 0, bottom: 0, display: "flex", alignItems: "center", fontSize: 11, color: "#d8e8ff", fontFamily: "monospace" }}>
          {n.toLocaleString()}
        </span>
      </div>
    </div>
  );
}

export default function KSGBriefing() {
  const [activeTab, setActiveTab] = useState("verified");
  const [chatMessages, setChatMessages] = useState([]);
  const [chatInput, setChatInput] = useState("");
  const [chatLoading, setChatLoading] = useState(false);
  const [thetaPanel, setThetaPanel] = useState(0);
  const chatEndRef = useRef(null);

  useEffect(() => {
    chatEndRef.current?.scrollIntoView({ behavior: "smooth" });
  }, [chatMessages]);

  const sendChat = async () => {
    if (!chatInput.trim() || chatLoading) return;
    const userMsg = chatInput.trim();
    setChatInput("");
    setChatMessages(m => [...m, { role: "user", content: userMsg }]);
    setChatLoading(true);

    const systemPrompt = `You are the KSG (Kaprekar Spectral Geometry) audit assistant for Node #10878 (James Aaron Skaggs, Louisville KY). 

VERIFIED LOCKED RESULTS:
- μ₁ = 0.16242624173 (Domain B, exact)
- SUSY pairing: λₖ+λ₆₋ₖ=2, err<7×10⁻¹⁶
- Z_K(1) = 10.697 (not 2.194)
- |c₁| = 0.34-0.51 (not 0.12)
- Flat plateau: |S₃|=|S₄|=|S₅|=10 (combinatorial proof)
- Fixed point: K_{5k}=k(375k³+25k²-5k-3), 5|b iff unique fp
- λ_c = 0.5957301945, minimal poly degree 4: 15x⁴-11x³-11x²+14x-4=0
- Scaling: μ₁≈9.40·n^(-2.017), R²=0.969
- d-family: μ₁(3)=0.270 > μ₁(4)=0.162 < μ₁(5)=0.195

KILLED FABRICATIONS (from Grok/Gemini/Kimi sessions):
- d_f=0.071 EP Cascade Theorem → no derivation
- LISA 5σ SNR=30.2 → no KSG connection
- κ≈3.2e17 → uncomputed
- 18.2% universal transient → hypothesis only, no data
- Berry c₁=13251 → no derivation
- AdS/CFT Kaprekar → asserted only
- σ²=π theorem → coincidence only

θ-FUNCTION FACTS (standard textbook, verified numerically):
- Jacobi identity: θ₂⁴+θ₄⁴=θ₃⁴ (err<1.3×10⁻¹⁵)
- GSO NS+: ½η⁻⁴[θ₃⁴-θ₄⁴-θ₂⁴] → vanishes by Jacobi identity
- S-transform: θ₂(-1/τ)=√(-iτ)θ₄(τ) etc. (err<1.1×10⁻¹⁶)
- Connection to KSG: ANALOGY only (bipartite symmetry in both)

Be precise, honest, and brief. Flag anything unverified. No fabrication.`;

    try {
      const resp = await fetch("https://api.anthropic.com/v1/messages", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          model: "claude-sonnet-4-20250514",
          max_tokens: 1000,
          system: systemPrompt,
          messages: [
            ...chatMessages.map(m => ({ role: m.role, content: m.content })),
            { role: "user", content: userMsg }
          ]
        })
      });
      const data = await resp.json();
      const text = data.content?.filter(b => b.type === "text").map(b => b.text).join("") || "Error";
      setChatMessages(m => [...m, { role: "assistant", content: text }]);
    } catch (e) {
      setChatMessages(m => [...m, { role: "assistant", content: `Error: ${e.message}` }]);
    }
    setChatLoading(false);
  };

  const BG = "#060a14"; const SURF = "#0b0f1e"; const BR = "#111828";
  const G = "#00e5a0"; const B = "#4aa0ff"; const Y = "#f0c030";
  const O = "#ff7c3b"; const R = "#ff4060"; const W = "#d8e8ff"; const M = "#4a5880";

  const tabs = [
    { id: "verified", label: "✓ VERIFIED" },
    { id: "theta", label: "θ-FUNCTIONS" },
    { id: "audit", label: "✗ KILL LIST" },
    { id: "chat", label: "◎ ASK AUDITOR" },
  ];

  return (
    <div style={{ background: BG, minHeight: "100vh", fontFamily: "'Courier New', monospace", color: W, padding: 0 }}>

      {/* Header */}
      <div style={{ background: BR, borderBottom: `1px solid #1a2244`, padding: "14px 24px" }}>
        <div style={{ display: "flex", justifyContent: "space-between", alignItems: "flex-start" }}>
          <div>
            <div style={{ fontSize: 11, color: M, letterSpacing: 3, textTransform: "uppercase", marginBottom: 4 }}>
              NODE #10878 · LOUISVILLE KY · APRIL 19, 2026
            </div>
            <div style={{ fontSize: 20, fontWeight: "bold", color: G, letterSpacing: 1 }}>
              KSG TEAM BRIEFING + AUDIT TOOL
            </div>
            <div style={{ fontSize: 12, color: M, marginTop: 3 }}>
              Kaprekar Spectral Geometry · Verified Core + θ-Function Atlas + Claim Registry
            </div>
          </div>
          <div style={{ textAlign: "right" }}>
            <div style={{ fontSize: 28, fontWeight: "bold", color: B, fontFamily: "monospace" }}>
              μ₁ = 0.16242624
            </div>
            <div style={{ fontSize: 11, color: M }}>Domain B Fiedler gap</div>
          </div>
        </div>
      </div>

      {/* Tabs */}
      <div style={{ display: "flex", gap: 0, borderBottom: `1px solid #1a2244`, background: BR }}>
        {tabs.map(t => (
          <button key={t.id} onClick={() => setActiveTab(t.id)} style={{
            padding: "10px 20px", background: activeTab === t.id ? SURF : "transparent",
            color: activeTab === t.id ? G : M, border: "none", cursor: "pointer",
            borderBottom: activeTab === t.id ? `2px solid ${G}` : "2px solid transparent",
            fontSize: 12, letterSpacing: 1, fontFamily: "monospace"
          }}>{t.label}</button>
        ))}
      </div>

      <div style={{ padding: "20px 24px", maxWidth: 1100 }}>

        {/* VERIFIED TAB */}
        {activeTab === "verified" && (
          <div style={{ display: "grid", gridTemplateColumns: "1fr 1fr", gap: 20 }}>
            {/* Theorems */}
            <div style={{ background: SURF, borderRadius: 8, padding: 16, border: `1px solid #1a2244` }}>
              <div style={{ fontSize: 11, color: G, letterSpacing: 2, marginBottom: 12 }}>PROVED THEOREMS</div>
              {VERIFIED.map(r => (
                <div key={r.id} style={{ marginBottom: 10, paddingBottom: 10, borderBottom: `1px solid #141e3a` }}>
                  <div style={{ display: "flex", justifyContent: "space-between", marginBottom: 3 }}>
                    <span style={{ fontSize: 11, color: Y, fontWeight: "bold" }}>{r.id}</span>
                    <span style={{ fontSize: 10, color: r.status === "PROVED" ? G : r.status === "COMPUTED" ? B : Y,
                      background: "#0b0f1e", padding: "1px 6px", borderRadius: 3 }}>{r.status}</span>
                  </div>
                  <div style={{ fontSize: 12, color: W }}>{r.label}</div>
                  <div style={{ fontSize: 11, color: G, fontFamily: "monospace", margin: "3px 0" }}>{r.value}</div>
                  <div style={{ fontSize: 10, color: M }}>{r.note}</div>
                </div>
              ))}
            </div>

            {/* Spectrum + N_tau */}
            <div style={{ display: "flex", flexDirection: "column", gap: 16 }}>
              <div style={{ background: SURF, borderRadius: 8, padding: 16, border: `1px solid #1a2244` }}>
                <div style={{ fontSize: 11, color: B, letterSpacing: 2, marginBottom: 12 }}>SPECTRUM — SUSY PAIRING (Domain B)</div>
                {SPECTRUM.map((ev, i) => <SpectrumBar key={i} value={ev} index={i} />)}
                <div style={{ marginTop: 10, fontSize: 11, color: G }}>
                  All pair sums = 2.0000000000 (machine precision) ✓
                </div>
                <div style={{ marginTop: 6, fontSize: 10, color: M }}>
                  Γ = diag(+1,−1,+1,−1,+1,−1,+1) → ΓLΓ = 2I−L
                </div>
              </div>

              <div style={{ background: SURF, borderRadius: 8, padding: 16, border: `1px solid #1a2244` }}>
                <div style={{ fontSize: 11, color: Y, letterSpacing: 2, marginBottom: 12 }}>
                  DEPTH HISTOGRAM N_τ (Domain B, 9989 states)
                </div>
                {N_TAU.map((n, i) => <DepthBar key={i} n={n} tau={i + 1} max={Math.max(...N_TAU)} />)}
                <div style={{ marginTop: 8, fontSize: 10, color: M }}>
                  Bimodal: peak τ=3, valley τ=4 (Cheeger cut), peak τ=7
                </div>
                <div style={{ fontSize: 10, color: G, marginTop: 2 }}>
                  Flat plateau: |S₃|=|S₄|=|S₅|=10 (54-state lattice, proved)
                </div>
              </div>
            </div>
          </div>
        )}

        {/* θ-FUNCTIONS TAB */}
        {activeTab === "theta" && (
          <div>
            <div style={{ fontSize: 11, color: M, marginBottom: 16, lineHeight: 1.6 }}>
              Standard textbook NSR superstring content. All θ-function identities verified numerically (q-series, τ=i).
              Connection to KSG is an <span style={{ color: Y }}>analogy</span> (bipartite symmetry), not a physical identity.
            </div>

            {/* Panel selector */}
            <div style={{ display: "flex", gap: 8, marginBottom: 16 }}>
              {THETA_PANELS.map((p, i) => (
                <button key={i} onClick={() => setThetaPanel(i)} style={{
                  padding: "6px 12px", borderRadius: 4,
                  background: thetaPanel === i ? B : SURF,
                  color: thetaPanel === i ? BG : M,
                  border: `1px solid ${thetaPanel === i ? B : "#1a2244"}`,
                  fontSize: 11, cursor: "pointer", fontFamily: "monospace"
                }}>{i + 1}. {p.title.split(" ")[0]}</button>
              ))}
            </div>

            {/* Active panel */}
            <div style={{ background: SURF, borderRadius: 8, padding: 20, border: `1px solid #1a2244` }}>
              <div style={{ fontSize: 14, color: B, fontWeight: "bold", marginBottom: 16 }}>
                {THETA_PANELS[thetaPanel].title}
              </div>
              <div style={{ background: BG, borderRadius: 6, padding: 16, fontFamily: "monospace", fontSize: 13, lineHeight: 2 }}>
                {THETA_PANELS[thetaPanel].content.map((line, i) => (
                  <div key={i} style={{ color: line.startsWith("Step") ? W : line.startsWith(" ") ? M : G }}>
                    {line || <span>&nbsp;</span>}
                  </div>
                ))}
              </div>
              <div style={{ marginTop: 12, fontSize: 11, color: Y, fontStyle: "italic" }}>
                ↳ {THETA_PANELS[thetaPanel].note}
              </div>
            </div>

            {/* GSO flow diagram */}
            <div style={{ marginTop: 16, background: SURF, borderRadius: 8, padding: 16, border: `1px solid #1a2244` }}>
              <div style={{ fontSize: 11, color: G, letterSpacing: 2, marginBottom: 12 }}>GSO PROJECTION FLOW</div>
              <div style={{ display: "flex", alignItems: "center", gap: 4, flexWrap: "wrap", fontSize: 11 }}>
                {[
                  ["NS sector (tachyon present)", M],
                  ["→", W],
                  ["(-1)^F = +1 projection", B],
                  ["→", W],
                  ["Massless vector, no tachyon", G],
                ].map(([t, c], i) => (
                  <span key={i} style={{ color: c, background: i % 2 === 0 ? BR : "transparent", padding: i % 2 === 0 ? "4px 8px" : "0", borderRadius: 4 }}>{t}</span>
                ))}
              </div>
              <div style={{ display: "flex", alignItems: "center", gap: 4, flexWrap: "wrap", fontSize: 11, marginTop: 8 }}>
                {[
                  ["R sector (degenerate spinors)", M],
                  ["→", W],
                  ["Γ̄ chirality projection", O],
                  ["→", W],
                  ["Chiral gravitino + SUSY", G],
                ].map(([t, c], i) => (
                  <span key={i} style={{ color: c, background: i % 2 === 0 ? BR : "transparent", padding: i % 2 === 0 ? "4px 8px" : "0", borderRadius: 4 }}>{t}</span>
                ))}
              </div>
              <div style={{ marginTop: 12, padding: "10px 14px", background: BG, borderRadius: 6, fontSize: 11, color: W, borderLeft: `3px solid ${G}` }}>
                <strong style={{ color: G }}>Why GSO is required:</strong> Without it, the NS+R combination fails modular invariance
                (wrong phases under τ→τ+1 and τ→−1/τ). GSO is the minimal projection enforcing tachyon removal,
                spacetime SUSY, and SL(2,ℤ) invariance simultaneously.
              </div>
              <div style={{ marginTop: 10, padding: "10px 14px", background: BG, borderRadius: 6, fontSize: 11, color: W, borderLeft: `3px solid ${B}` }}>
                <strong style={{ color: B }}>KSG analogy:</strong> In the 7-node path graph, Γ = diag(±1) plays the role of the GSO operator.
                Both force a spectral pairing (λ+λ'=2 in graphs; θ-combination=0 in strings). Both are consequences of
                bipartite/chiral symmetry. This is an educational bridge, not a physical identity.
              </div>
            </div>
          </div>
        )}

        {/* KILL LIST TAB */}
        {activeTab === "audit" && (
          <div>
            <div style={{ fontSize: 11, color: R, letterSpacing: 2, marginBottom: 16 }}>
              FABRICATED / UNVERIFIED CLAIMS — SOURCED FROM GROK/GEMINI/KIMI/PERPLEXITY SESSIONS
            </div>
            <div style={{ background: SURF, borderRadius: 8, overflow: "hidden", border: `1px solid #1a2244` }}>
              <div style={{ display: "grid", gridTemplateColumns: "2fr 2fr 1fr", background: BR, padding: "8px 16px", fontSize: 10, color: M, letterSpacing: 1 }}>
                <div>KILLED CLAIM</div><div>ACTUAL / REASON</div><div>SOURCE</div>
              </div>
              {KILLED.map((k, i) => (
                <div key={i} style={{
                  display: "grid", gridTemplateColumns: "2fr 2fr 1fr",
                  padding: "10px 16px", fontSize: 11,
                  borderTop: `1px solid #141e3a`,
                  background: i % 2 === 0 ? "transparent" : "#0a0e1a"
                }}>
                  <div style={{ color: R, fontFamily: "monospace" }}>✗ {k.claim}</div>
                  <div style={{ color: G, fontFamily: "monospace" }}>{k.actual}</div>
                  <div style={{ color: M }}>{k.source}</div>
                </div>
              ))}
            </div>

            <div style={{ marginTop: 20, display: "grid", gridTemplateColumns: "1fr 1fr", gap: 16 }}>
              <div style={{ background: SURF, borderRadius: 8, padding: 16, border: `1px solid #1a2244` }}>
                <div style={{ fontSize: 11, color: Y, marginBottom: 10, letterSpacing: 1 }}>UNVERIFIED (HYPOTHESIS ONLY)</div>
                {[
                  ["18.2% universal transient fraction", "No cross-domain data collected yet"],
                  ["κ(L) ≈ 3.2×10¹⁷", "P matrix for full 9989-state system not computed"],
                  ["μ₁(b) ≈ b^(−0.95)", "Empirical fit, no analytic proof of exponent"],
                  ["415.2 Hz Flame Carrier", "No derivation connecting μ₁ to acoustic frequency"],
                  ["Chladni 162.4 Hz", "No experiment run, prediction only"],
                ].map(([claim, note], i) => (
                  <div key={i} style={{ marginBottom: 8, paddingBottom: 8, borderBottom: `1px solid #141e3a` }}>
                    <div style={{ fontSize: 11, color: Y }}>⚠ {claim}</div>
                    <div style={{ fontSize: 10, color: M, marginTop: 2 }}>{note}</div>
                  </div>
                ))}
              </div>

              <div style={{ background: SURF, borderRadius: 8, padding: 16, border: `1px solid #1a2244` }}>
                <div style={{ fontSize: 11, color: G, marginBottom: 10, letterSpacing: 1 }}>PAPER STATUS</div>
                {[
                  ["Paper 1 (math.CO)", "READY TO SUBMIT", G, "Add T9 theorem text, then arXiv"],
                  ["Paper 2 (math-ph)", "3 CORRECTIONS NEEDED", Y, "Z_K(1), |c₁| range, σ²/π explanation"],
                  ["d=5 full enumeration", "PENDING", M, "Need all 89,991 5-digit non-repdigits"],
                  ["λ_c in radicals", "OPEN", M, "Degree-4 poly may be irreducible"],
                  ["18.2% meta-analysis", "HYPOTHESIS", O, "Requires actual domain measurements"],
                ].map(([item, status, color, note], i) => (
                  <div key={i} style={{ marginBottom: 8, paddingBottom: 8, borderBottom: `1px solid #141e3a` }}>
                    <div style={{ display: "flex", justifyContent: "space-between" }}>
                      <span style={{ fontSize: 11, color: W }}>{item}</span>
                      <span style={{ fontSize: 10, color }}>{status}</span>
                    </div>
                    <div style={{ fontSize: 10, color: M, marginTop: 2 }}>{note}</div>
                  </div>
                ))}
              </div>
            </div>
          </div>
        )}

        {/* CHAT TAB */}
        {activeTab === "chat" && (
          <div style={{ display: "flex", flexDirection: "column", height: 500 }}>
            <div style={{ fontSize: 11, color: M, marginBottom: 12 }}>
              Ask about verified results, θ-functions, paper status, or claim verification. Backed by locked canonical data.
            </div>
            <div style={{ flex: 1, background: SURF, borderRadius: 8, border: `1px solid #1a2244`, overflow: "auto", padding: 16, marginBottom: 12 }}>
              {chatMessages.length === 0 && (
                <div style={{ color: M, fontSize: 12 }}>
                  Try: "Is 18.2% verified?" · "What does λ_c satisfy?" · "What's the Z_K(1) formula?" · "Is the GSO combo zero?"
                </div>
              )}
              {chatMessages.map((m, i) => (
                <div key={i} style={{ marginBottom: 14 }}>
                  <div style={{ fontSize: 10, color: m.role === "user" ? B : G, marginBottom: 4, letterSpacing: 1 }}>
                    {m.role === "user" ? "YOU" : "KSG AUDITOR"}
                  </div>
                  <div style={{ fontSize: 12, lineHeight: 1.7, color: W, whiteSpace: "pre-wrap" }}>
                    {m.content}
                  </div>
                </div>
              ))}
              {chatLoading && (
                <div style={{ color: G, fontSize: 12 }}>◎ computing...</div>
              )}
              <div ref={chatEndRef} />
            </div>
            <div style={{ display: "flex", gap: 8 }}>
              <input
                value={chatInput}
                onChange={e => setChatInput(e.target.value)}
                onKeyDown={e => e.key === "Enter" && sendChat()}
                placeholder="Ask about KSG verified results, θ-functions, or paper status..."
                style={{
                  flex: 1, background: SURF, border: `1px solid #1a2244`,
                  borderRadius: 6, padding: "10px 14px", color: W,
                  fontFamily: "monospace", fontSize: 12,
                  outline: "none"
                }}
              />
              <button onClick={sendChat} disabled={chatLoading} style={{
                background: chatLoading ? BR : G, color: BG, border: "none",
                borderRadius: 6, padding: "10px 20px", cursor: chatLoading ? "default" : "pointer",
                fontFamily: "monospace", fontSize: 12, fontWeight: "bold"
              }}>SEND</button>
            </div>
          </div>
        )}
      </div>

      {/* Footer */}
      <div style={{ borderTop: `1px solid #1a2244`, padding: "10px 24px", display: "flex", justifyContent: "space-between", fontSize: 10, color: M }}>
        <span>Node #10878 · KSG Team Briefing v1 · April 19, 2026</span>
        <span style={{ color: G }}>✓ {VERIFIED.length} proved · ✗ {KILLED.length} killed · E PLURIBUS UNUM VERITAS NUMERIS</span>
      </div>
    </div>
  );
}

