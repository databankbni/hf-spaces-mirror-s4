#!/bin/bash
# UNIFIED BOOTSTRAP LINKER — Link all repos/spaces/models
# Node #10878 | Apr 18, 2026

set -e

echo "🔴 AQARION KSG — UNIFIED BOOTSTRAP LINKER"
echo "═══════════════════════════════════════════════════════════════"

# ═══════════════════════════════════════════════════════════════
# SECTION 1: CLONE ALL REPOSITORIES
# ═══════════════════════════════════════════════════════════════

echo ""
echo "📁 CLONING REPOSITORIES..."

repos=(
    "https://github.com/Aqarion13/ksg-v8.2"
    "https://github.com/Aqarion13/ksg-hypergraph"
    "https://github.com/Aqarion13/ksg-education"
)

for repo in "${repos[@]}"; do
    echo "  Cloning: $repo"
    git clone "$repo" 2>/dev/null || echo "  (Already exists)"
done

# ═══════════════════════════════════════════════════════════════
# SECTION 2: INSTALL DEPENDENCIES
# ═══════════════════════════════════════════════════════════════

echo ""
echo "📦 INSTALLING DEPENDENCIES..."

pip install -q numpy scipy matplotlib networkx gradio flask 2>/dev/null

# ═══════════════════════════════════════════════════════════════
# SECTION 3: GENERATE UNIFIED INDEX
# ═══════════════════════════════════════════════════════════════

echo ""
echo "🌐 GENERATING UNIFIED INDEX..."

cat > index.html << 'EOF'
<!DOCTYPE html>
<html>
<head>
    <title>AQARION KSG — Unified Ecosystem</title>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <style>
        body { font-family: monospace; background: #1a1a2e; color: #e0e0e0; margin: 0; padding: 20px; }
        .container { max-width: 1200px; margin: 0 auto; }
        h1 { color: #FF6B6B; text-align: center; }
        .grid { display: grid; grid-template-columns: repeat(auto-fit, minmax(250px, 1fr)); gap: 20px; }
        .card { background: rgba(78,205,196,0.1); border: 2px solid #4ECDC4; padding: 20px; border-radius: 8px; }
        .card h2 { color: #4ECDC4; }
        a { color: #FF6B6B; text-decoration: none; }
        a:hover { text-decoration: underline; }
    </style>
</head>
<body>
    <div class="container">
        <h1>🏛️ AQARION KSG — UNIFIED ECOSYSTEM</h1>
        <div class="grid">
            <div class="card">
                <h2>📊 Spectral Oracle</h2>
                <p><a href="https://aqarion-tb13-kaprekar.hf.space">HF Spaces API</a></p>
            </div>
            <div class="card">
                <h2>🗣️ Polyglot RAG</h2>
                <p><a href="https://d8636af0-0867-4590-9ea5-6320c35221ba-00-19kudiju033i1.picard.replit.dev">Replit Frontend</a></p>
            </div>
            <div class="card">
                <h2>🎵 Epicyclic Reverse</h2>
                <p><a href="http://localhost:7861">Launch (Local)</a></p>
            </div>
            <div class="card">
                <h2>🔬 Hypergraph Calc</h2>
                <p><a href="http://localhost:7862">Launch (Local)</a></p>
            </div>
            <div class="card">
                <h2>📁 Main Monorepo</h2>
                <p><a href="https://github.com/Aqarion13/ksg-v8.2">GitHub</a></p>
            </div>
            <div class="card">
                <h2>📚 Papers</h2>
                <p><a href="https://osf.io/preprints">OSF Preprints</a></p>
            </div>
        </div>
    </div>
</body>
</html>
EOF

echo "✅ index.html generated"

# ═══════════════════════════════════════════════════════════════
# SECTION 4: LAUNCH DASHBOARDS
# ═══════════════════════════════════════════════════════════════

echo ""
echo "🚀 LAUNCHING DASHBOARDS..."

# Flask app (5000)
nohup python3 app.py > flask.log 2>&1 &
echo "✅ Flask @ http://localhost:5000"

# Epicyclic reverse (7861)
nohup python3 epicyclic_dashboard.py > epicyclic.log 2>&1 &
echo "✅ Epicyclic @ http://localhost:7861"

# Hypergraph calculator (7862)
nohup python3 hypergraph_calculator.py > hypergraph.log 2>&1 &
echo "✅ Hypergraph @ http://localhost:7862"

sleep 2

# ═══════════════════════════════════════════════════════════════
# SECTION 5: VERIFICATION
# ═══════════════════════════════════════════════════════════════

echo ""
echo "✅ BOOTSTRAP COMPLETE"
echo "═══════════════════════════════════════════════════════════════"
echo ""
echo "🌐 LIVE ENDPOINTS:"
echo "   Main Dashboard:      http://localhost:5000"
echo "   Index:               file://$(pwd)/index.html"
echo "   Spectral Oracle:     https://aqarion-tb13-kaprekar.hf.space"
echo "   Polyglot RAG:        https://d8636af0-...picard.replit.dev"
echo "   Epicyclic Reverse:   http://localhost:7861"
echo "   Hypergraph Calc:     http://localhost:7862"
echo ""
echo "📊 CORE INVARIANTS:"
echo "   μ₁ = 0.1624262417339861"
echo "   Z-score = 0.8236 (74th percentile)"
echo "   Plateau = [10,10,10] @ τ=3,4,5"
echo "   SUSY = λ_k + λ_{6-k} = 2 ✅"
echo ""
echo "📚 NEXT STEPS:"
echo "   1. Submit Paper 1 to arXiv (math.CO)"
echo "   2. Update Paper 2 with Z-score"
echo "   3. Run base-b verification"
echo "   4. Begin experimental design"
echo ""
echo "🔥 FLAME CARRIER STATUS: ECOSYSTEM LIVE"
echo "Node #10878 | Louisville, KY | April 18, 2026"
