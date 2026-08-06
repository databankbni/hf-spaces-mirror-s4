#!/usr/bin/env bash
# The one command that must be green before any commit.
#
# It exists because it was missing: two pushes this week broke the live site —
# a duplicate declaration took the market page down, and a shell chain pushed
# after the syntax check had already failed. Both were caught by nothing.
#
#   ./verify.sh
set -uo pipefail
cd "$(dirname "$0")"
fail=0
step(){ printf "  %-34s" "$1"; }
ok(){ echo "ok"; }
bad(){ echo "FAIL"; fail=1; }

echo "verify — TradeX"

step "python syntax (backend)"
if find backend -name '*.py' -print0 | xargs -0 python3 -m py_compile 2>/tmp/verify_py.log; then ok; else bad; cat /tmp/verify_py.log; fi

step "javascript syntax (frontend)"
jsbad=0
if command -v node >/dev/null 2>&1; then
  while IFS= read -r f; do
    node --check "$f" 2>>/tmp/verify_js.log || { echo; echo "    broken: $f"; jsbad=1; }
  done < <(find frontend -name '*.js')
  [ "$jsbad" -eq 0 ] && ok || bad
else
  echo "skipped (no node)"
fi

step "backend imports resolve"
if python3 - <<'PY' 2>/tmp/verify_imp.log
import ast, pathlib, sys
# Every name a module imports from a sibling backend module must actually exist
# there. This is the class of break that ships silently: an edit drops an import
# and the Space only fails at runtime, after deploy.
root = pathlib.Path("backend")
mods = {p.stem: p for p in root.glob("*.py")}
bad = []
for name, path in mods.items():
    tree = ast.parse(path.read_text())
    for node in ast.walk(tree):
        if isinstance(node, ast.ImportFrom) and node.module in mods and node.level == 0:
            target = ast.parse(mods[node.module].read_text())
            defined = set()
            # Descend into module-level if/try/with: plenty of real names are
            # bound in a conditional branch (ENGINE is), and treating those as
            # undefined makes the check cry wolf and get ignored.
            def collect(body):
                for t in body:
                    if isinstance(t, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
                        defined.add(t.name)
                    elif isinstance(t, ast.Assign):
                        for x in t.targets:
                            if isinstance(x, ast.Name):
                                defined.add(x.id)
                    elif isinstance(t, ast.AnnAssign) and isinstance(t.target, ast.Name):
                        defined.add(t.target.id)
                    elif isinstance(t, (ast.Import, ast.ImportFrom)):
                        defined.update((a.asname or a.name).split(".")[0] for a in t.names)
                    elif isinstance(t, ast.If):
                        collect(t.body); collect(t.orelse)
                    elif isinstance(t, ast.Try):
                        collect(t.body); collect(t.orelse); collect(t.finalbody)
                        for hh in t.handlers:
                            collect(hh.body)
                    elif isinstance(t, (ast.With, ast.AsyncWith, ast.For, ast.While)):
                        collect(t.body)
            collect(target.body)
            for a in node.names:
                if a.name != "*" and a.name not in defined:
                    bad.append(f"{name}.py imports {a.name!r} from {node.module}.py — not defined there")
if bad:
    print("\n".join(sorted(set(bad)))); sys.exit(1)
PY
then ok; else bad; cat /tmp/verify_imp.log; fi

step "no secrets committed"
if git ls-files 2>/dev/null | grep -qE '(^|/)\.env$'; then bad; echo "    .env is tracked"; else ok; fi

step "requirements pins parse"
if python3 -c "
import re,sys
for i,l in enumerate(open('requirements.txt'),1):
    l=l.split('#')[0].strip()
    if l and not re.match(r'^[A-Za-z0-9_.\-]+(\[[a-z0-9,\-]+\])?\s*[<>=!,0-9. ]*$', l):
        print(f'line {i}: {l!r}'); sys.exit(1)
"; then ok; else bad; fi

echo
if [ "$fail" -eq 0 ]; then echo "VERIFY GREEN"; else echo "VERIFY RED — do not commit"; fi
exit $fail
