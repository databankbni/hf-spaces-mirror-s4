#!/bin/bash 

# ============================================================
#  PROF AWASTHI SITE — TARGETED AUDIT v2
#  Skips: React setup, pages, data, theme (all confirmed ✅)
#  Checks: Build, Git, Deploy-readiness, Enhancements
#  Run: bash audit.sh
# ============================================================

GREEN='\033[0;32m'
RED='\033[0;31m'
YELLOW='\033[1;33m'
BLUE='\033[0;34m'
CYAN='\033[0;36m'
NC='\033[0m'

PASS=0
FAIL=0
WARN=0

check() {
  if eval "$2" &>/dev/null; then
    echo -e "  ${GREEN}✅ PASS${NC} — $1"
    ((PASS++))
  else
    echo -e "  ${RED}❌ FAIL${NC} — $1"
    ((FAIL++))
  fi
}

warn() {
  if eval "$2" &>/dev/null; then
    echo -e "  ${GREEN}✅ DONE${NC} — $1"
    ((PASS++))
  else
    echo -e "  ${YELLOW}⚠️  TODO${NC} — $1"
    ((WARN++))
  fi
}

echo ""
echo -e "${BLUE}╔══════════════════════════════════════════════╗${NC}"
echo -e "${BLUE}║   🎓 PROF AWASTHI SITE — DEPLOY AUDIT v2    ║${NC}"
echo -e "${BLUE}║   (Foundation already confirmed ✅ — skipped) ║${NC}"
echo -e "${BLUE}╚══════════════════════════════════════════════╝${NC}"
echo ""

# ── SKIPPED (confirmed in progress report) ───────────────────
echo -e "${CYAN}[SKIPPED — Already Confirmed ✅]${NC}"
echo -e "  ✅ React 18 + Vite + Tailwind installed"
echo -e "  ✅ App.jsx integrated (2500+ lines)"
echo -e "  ✅ All 5 pages functional (Feed, About, Projects, Publications, Contact)"
echo -e "  ✅ Professor data seeded (7 publications, 6 projects, 5 posts)"
echo -e "  ✅ Dark academic theme applied"
echo -e "  ✅ Interactivity working (likes, comments, filters, form)"
echo -e "  ✅ Dev server running at localhost:5173"
echo ""

# ── 1. PRODUCTION BUILD ──────────────────────────────────────
echo -e "${BLUE}[1] PRODUCTION BUILD TEST${NC}"
echo -e "  🔄 Running npm run build — please wait..."
if npm run build > /tmp/build_output.txt 2>&1; then
  echo -e "  ${GREEN}✅ PASS${NC} — Build succeeded"
  ((PASS++))
  check "dist/ folder was created"        "[ -d dist ]"
  check "dist/index.html exists"          "[ -f dist/index.html ]"
  check "dist/assets/ folder exists"      "[ -d dist/assets ]"

  # Bundle size check
  BUNDLE_SIZE=$(du -sh dist/ 2>/dev/null | cut -f1)
  echo -e "  ${CYAN}ℹ️  INFO${NC} — Bundle size: ${BUNDLE_SIZE}"
else
  echo -e "  ${RED}❌ FAIL${NC} — Build FAILED. Errors below:"
  echo ""
  cat /tmp/build_output.txt | grep -E "error|Error|ERROR" | head -20
  echo ""
  echo -e "  ${RED}🛑 BLOCKER — Fix build errors before deploying${NC}"
  ((FAIL++))
fi
echo ""

# ── 2. GIT READINESS ─────────────────────────────────────────
echo -e "${BLUE}[2] GIT READINESS${NC}"
check "Git initialized (.git exists)"           "[ -d .git ]"
check "At least one commit made"                "git log --oneline -1 2>/dev/null"
warn  "Remote origin pointing to brianlupao123" "git remote get-url origin 2>/dev/null | grep -q 'brianlupao123'"
warn  ".gitignore exists"                       "[ -f .gitignore ]"
warn  "node_modules ignored"                    "grep -q 'node_modules' .gitignore 2>/dev/null"
warn  "dist/ ignored"                           "grep -q '^dist' .gitignore 2>/dev/null"
warn  ".env ignored"                            "grep -q '.env' .gitignore 2>/dev/null"

# Check for uncommitted changes
if git diff --quiet && git diff --staged --quiet 2>/dev/null; then
  echo -e "  ${GREEN}✅ CLEAN${NC} — No uncommitted changes"
  ((PASS++))
else
  echo -e "  ${YELLOW}⚠️  TODO${NC} — You have uncommitted changes (run: git add . && git commit)"
  ((WARN++))
fi

# Check if pushed to remote
if git log origin/main..HEAD --oneline 2>/dev/null | grep -q .; then
  echo -e "  ${YELLOW}⚠️  TODO${NC} — Commits not pushed yet (run: git push)"
  ((WARN++))
else
  echo -e "  ${GREEN}✅ SYNCED${NC} — All commits pushed to GitHub"
  ((PASS++))
fi
echo ""

# ── 3. VERCEL DEPLOYMENT ─────────────────────────────────────
echo -e "${BLUE}[3] VERCEL DEPLOYMENT${NC}"
warn "Vercel CLI installed"           "vercel --version 2>/dev/null"
warn "vercel.json config exists"      "[ -f vercel.json ]"
warn ".vercel/ folder exists (linked)" "[ -d .vercel ]"

# Check if there's a live deployment URL saved
if [ -f .vercel/project.json ]; then
  PROJECT_ID=$(cat .vercel/project.json | grep -o '"projectId":"[^"]*"' | cut -d'"' -f4)
  echo -e "  ${GREEN}✅ LINKED${NC} — Vercel project ID: ${PROJECT_ID}"
  ((PASS++))
else
  echo -e "  ${YELLOW}⚠️  TODO${NC} — Run 'vercel' to link and deploy"
  ((WARN++))
fi
echo ""

# ── 4. KNOWN GAPS (from progress report) ─────────────────────
echo -e "${BLUE}[4] KNOWN GAPS (from progress report)${NC}"
warn "EmailJS or Formspree in package.json (contact form backend)" \
     "grep -q 'emailjs\|formspree\|@emailjs' package.json 2>/dev/null"

warn "React Helmet installed (SEO meta tags)" \
     "grep -q 'react-helmet\|@vite-plugin-seo' package.json 2>/dev/null"

warn "SEO meta tags in index.html" \
     "grep -q 'og:title\|og:description\|twitter:card' index.html 2>/dev/null"

warn "Vercel Analytics in package.json" \
     "grep -q '@vercel/analytics' package.json 2>/dev/null"

warn "Framer Motion installed (animations)" \
     "grep -q 'framer-motion' package.json 2>/dev/null"

warn "Mobile viewport meta tag in index.html" \
     "grep -q 'viewport' index.html 2>/dev/null"
echo ""

# ── 5. CONTENT COMPLETENESS ──────────────────────────────────
echo -e "${BLUE}[5] CONTENT SPOT-CHECK${NC}"
check "Professor email in source"             "grep -rq 'deanceas@africau.edu' src/"
check "Google Scholar link in source"         "grep -rq 'scholar.google' src/"
check "Publications DOI links present"        "grep -rq 'doi.org' src/"
check "Lupao name in source"                "grep -rq 'Lupao' src/"
warn  "Professor photo or avatar placeholder" "grep -rq 'avatar\|YKA\|photo' src/"
warn  "ResearchGate link in source"           "grep -rq 'https://www.researchgate.net/profile/Brian_Lupao' src/"
echo ""

# ── 6. ENHANCEMENT OPPORTUNITIES ─────────────────────────────
echo -e "${BLUE}[6] ENHANCEMENT OPPORTUNITIES (ranked by impact)${NC}"
echo ""
echo -e "  ${CYAN}HIGH IMPACT — Do before sending to professor:${NC}"

if ! grep -rq 'og:title\|og:image' index.html 2>/dev/null; then
  echo -e "  ${YELLOW}[H1]${NC} Add OG meta tags → site looks professional when link is shared on WhatsApp/LinkedIn"
fi
if ! grep -rq 'framer-motion\|animate\|transition' src/ 2>/dev/null; then
  echo -e "  ${YELLOW}[H2]${NC} Add page fade-in animation → first impression when professor opens link"
fi
if ! grep -rq 'emailjs\|formspree' package.json 2>/dev/null; then
  echo -e "  ${YELLOW}[H3]${NC} Wire contact form with EmailJS → professor gets real emails from enquiries"
fi

echo ""
echo -e "  ${CYAN}MEDIUM IMPACT — Nice to have:${NC}"
if ! grep -rq '@vercel/analytics' package.json 2>/dev/null; then
  echo -e "  ${YELLOW}[M1]${NC} Add Vercel Analytics → see who visits (show professor as a feature)"
fi
if ! grep -rq 'react-helmet\|Helmet' src/ 2>/dev/null; then
  echo -e "  ${YELLOW}[M2]${NC} Add React Helmet SEO → each page gets its own title and description"
fi
echo -e "  ${YELLOW}[M3]${NC} Add professor's actual photo URL (replace YKA initials avatar)"

echo ""
echo -e "  ${CYAN}LOW IMPACT — Post-launch:${NC}"
echo -e "  ${YELLOW}[L1]${NC} Dark/Light mode toggle"
echo -e "  ${YELLOW}[L2]${NC} CMS integration (Notion API or Sanity) for professor to post independently"
echo -e "  ${YELLOW}[L3]${NC} Search across posts and publications"
echo ""

# ── FINAL SCORE ──────────────────────────────────────────────
echo -e "${BLUE}╔══════════════════════════════════════════════╗${NC}"
TOTAL=$((PASS + FAIL + WARN))
echo -e "  RESULTS: ${GREEN}${PASS} passed${NC} · ${RED}${FAIL} failed${NC} · ${YELLOW}${WARN} pending${NC} of ${TOTAL} checks"
echo ""

if [ $FAIL -eq 0 ] && [ $WARN -le 3 ]; then
  echo -e "  ${GREEN}🚀 READY TO DEPLOY — Run: vercel --prod${NC}"
elif [ $FAIL -eq 0 ]; then
  echo -e "  ${YELLOW}⚡ ALMOST THERE — Clear the ⚠️  TODOs above then: vercel --prod${NC}"
else
  echo -e "  ${RED}🛑 FIX BLOCKERS FIRST — ${FAIL} critical failure(s) above${NC}"
fi
echo -e "${BLUE}╚══════════════════════════════════════════════╝${NC}"
echo ""

# ── DEPLOY COMMANDS (printed if ready) ───────────────────────
if [ $FAIL -eq 0 ]; then
  echo -e "${CYAN}── QUICK DEPLOY COMMANDS ─────────────────────${NC}"
  echo -e "  git add ."
  echo -e "  git commit -m \"🚀 deploy: production build ready for professor review\""
  echo -e "  git push"
  echo -e "  vercel --prod"
  echo -e "${CYAN}───────────────────────────────────────────────${NC}"
  echo ""
fi
