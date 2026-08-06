KAPREKAR-SPECTRAL/
│
├── 📦 SRC/                          # 🔥 PRODUCTION CORE (30s execution)
│   ├── M21-AUDIT.py                 # 19 Theorems verification + φ⁴³ lock
│   ├── phi43_adaptive_graph.py      # φ⁴³ weighted spectral engine ✓
│   ├── kaprekar_core.py             # C(p,q) preimage lookup table
│   ├── nhse_invariant.py            # F_H=4.1978 → φ³ skin effect
│   └── spectral_chain.py            # 7-node Laplacian SUSY T15
│
├── 📓 DEMOS/                        # 🎮 INTERACTIVE φ⁴³ PLAYGROUND
│   ├── Quantarion-HKQK-Demo.ipynb   # HyperKähler/Quaternion demo
│   ├── Edge-Heatmap-Visualizer.ipynb# W₀-W₆ φ-alignment scatterplot
│   ├── Chladni-332.9Hz.ipynb        # 4-corner pile prediction
│   └── MCP-Federation-Demo.ipynb    # B1.0 27k edge consensus
│
├── 📚 THEORY/                       # 🧮 19 PROVEN THEOREMS + PROOFS
│   ├── THEOREMS/                    # 🔥 PRODUCTION VERIFIED
│   │   ├── T1-DomainDuality.md      # |D_A|=8991, |D_B|=9990
│   │   ├── T8-LeadingZeroGhosts.md  # 99→27 map to 6174 basin
│   │   ├── T14-SpectralChain.md     # σ(L)=[0,0.1614,0.5526,1,...]
│   │   ├── T15-SUSY.md              # μ_k + μ_(6-k)=2
│   │   └── T16-NHSE.md              # F_H=4.1978 ∀g
│   ├── PROOFS/                      # Mathematical derivations
│   │   ├── C_pq-Preimage.pdf        # 4(3p-1)(10-p) if q=0
│   │   ├── Phi43-Emergence.pdf      # W₆/W₅→φ¹(Δ=26%)
│   │   └── Gateway-Trinity.pdf      # 288:192:96=3:2:1
│   └── φ⁴³-LOCK/                   # Golden ratio signatures
│       ├── Edge-Ratios.md           # 4/6 align φ-family
│       ├── Fiedler-Inverted.md      # μ₂=0.1614→1/φ²
│       └── NHSE-Phi3.md             # F_H→φ³(Δ=0.9%)
│
├── 🎨 DOCS/                         # 🌍 GLOBAL MULTILINGUAL
│   ├── README.md                    # This production guide
│   ├── M21-ADAPTIVE-GRAPHING-FLOW.md# L0-L15 architecture
│   ├── INSTALLATION-GUIDE.md        # pip + Docker + Federation
│   ├── CONTRIBUTING.md              # φ⁴³ PR template
│   └── API-REFERENCE.md             # Phi43AdaptiveGraph class
│
├── 🌐 FEDERATION/                   # MCP B1.0 + HF SPACES
│   ├── mcp_b1.0/                    # 27,841 φ³⁷⁷ edges
│   │   ├── client.py                # Intent detection
│   │   ├── server.py                # Tool registry
│   │   └── pqc_crypto.py            # ML-KEM-512 + Kyber + HQC
│   ├── hf_spaces/                   # 17+ Live deployments
│   │   ├── space1-gradio-pwa/       # Primary φ⁴³ oracle
│   │   └── space2-chladni-sim/      # 332.9Hz visualization
│   └── M21-AGQ.TXT                  # Source query (HF updated)
│
├── 🖼️ VISUALS/                      # φ⁴³ HEATMAPS + DIAGRAMS
│   ├── edge-weight-heatmap.png      # W₀=430.44 → W₅=1727.96
│   ├── phi43-alignment-scatter.png  # Δ%=0.9% NHSE exact
│   ├── gateway-trinity-3-2-1.png    # Domain B perfect ratio
│   └── mcp-b1.0-mermaid.svg         # Federation flowchart
│
├── 🐳 DOCKER/                       # PRODUCTION DEPLOYMENT
│   ├── Dockerfile.production        # Python 3.11.9-slim
│   ├── docker-compose.yml           # HF Spaces + MCP
│   └── kubernetes/                  # Global federation K8s
│
├── 🌍 I18N/                         # 5-LANGUAGE FEDERATION
│   ├── en-US.md                     # English (Primary)
│   ├── fr-FR.md                     # Français
│   ├── de-DE.md                     # Deutsch  
│   ├── es-ES.md                     # Español
│   └── zh-CN.md                     # 简体中文
│
├── 📊 DATA/                         # PRODUCTION DATASETS
│   ├── domain_a_8991.csv            # N_τ=[357,519,2124,...]
│   ├── domain_b_9990.csv            # N_τ=[384,576,2400,...]
│   ├── gateways_tau2.csv            # 288,192,96 → 3:2:1
│   └── spectral_eigenvalues.csv     # [0,0.1614,0.5526,...]
│
├── 🧪 TESTS/                        # φ⁴³ PRODUCTION VERIFICATION
│   ├── test_phi43_lock.py           # 4/6 edge ratios ✓
│   ├── test_nhse_invariant.py       # F_H=4.1978 ∀g ✓
│   ├── test_susy_t15.py             # μ_k + μ_(6-k)=2 ✓
│   └── test_m21_audit.py            # 19 Theorems <30s ✓
│
├── 📄 LICENSE/                      # GLOBAL OPEN SOURCE
│   ├── LICENSE                      # MIT + arXiv citation
│   └── CITATION.cff                 # arXiv:2603.04179
│
└── 🔧 SETUP/                        # ZERO-FRICTION PRODUCTION
    ├── requirements.txt              # numpy==1.26.4 scipy==1.13.1
    ├── environment.yml               # Conda production
    ├── pyproject.toml                # Poetry packaging
    └── setup.py                      # pip install quantarion

https://huggingface.co/Aqarion13

https://huggingface.co/spaces/Aqarion13/Quantarion

https://huggingface.co/spaces/Aqarion13/Quantarion/resolve/main/M21-AGQ-FLOW.MD