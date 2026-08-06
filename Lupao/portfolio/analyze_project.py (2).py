#!/usr/bin/env python3
"""
Project Analyzer — Enhanced for Deployment Diagnostics
=======================================================
Scans your codebase and produces a deployment-ready report covering:
  • Full project structure + technology stack
  • Render (frontend static site) readiness
  • Hugging Face Spaces (backend Docker) readiness
  • Git LFS / binary file detection (the HF push blocker)
  • CORS configuration check
  • Environment variable audit
  • API wiring audit (frontend calls vs backend routes)
  • Cold-start / timeout configuration
  • Dockerfile and server.js analysis

Usage:
  python analyze_project.py .
  python analyze_project.py /path/to/project --output analysis
  python analyze_project.py . --output analysis && cat analysis/DEPLOYMENT_REPORT.md
"""

import os
import sys
import json
import re
import ast
import hashlib
import argparse
import time
import subprocess
from pathlib import Path
from collections import defaultdict, Counter
from datetime import datetime

# ─── Configuration ────────────────────────────────────────────────────────────

IGNORE_DIRS = {
    "node_modules", ".git", "dist", "build", ".next", "out", "coverage",
    "__pycache__", ".pytest_cache", "venv", "env", ".venv",
    "vendor", ".idea", ".vscode", "tmp", "temp", "cache", ".cache",
    "eggs", ".eggs", "htmlcov", ".tox", ".mypy_cache",
    ".dart_tool", ".pub-cache",
}

IGNORE_EXTENSIONS = {
    ".pyc", ".pyo", ".class", ".o", ".obj", ".exe", ".dll", ".so",
    ".dylib", ".lock", ".log", ".DS_Store", ".ico",
}

BINARY_EXTENSIONS = {
    ".png", ".jpg", ".jpeg", ".gif", ".svg", ".webp", ".bmp", ".tiff",
    ".pdf", ".zip", ".tar", ".gz", ".rar", ".7z", ".mp4", ".mp3",
    ".mov", ".avi", ".woff", ".woff2", ".ttf", ".eot", ".otf",
}

# Extensions HuggingFace rejects if not LFS-tracked
HF_REJECTED_EXTENSIONS = {
    ".jpg", ".jpeg", ".JPG", ".JPEG", ".png", ".PNG",
    ".mp4", ".MP4", ".mov", ".MOV", ".avi", ".AVI",
    ".gif", ".GIF", ".webp", ".WEBP", ".bmp", ".BMP",
    ".pdf", ".PDF", ".zip", ".ZIP", ".gz", ".tar",
}

LANG_MAP = {
    ".py": "Python", ".js": "JavaScript", ".ts": "TypeScript",
    ".jsx": "React JSX", ".tsx": "React TSX", ".dart": "Dart",
    ".java": "Java", ".kt": "Kotlin", ".swift": "Swift",
    ".go": "Go", ".rs": "Rust", ".cpp": "C++", ".c": "C",
    ".cs": "C#", ".rb": "Ruby", ".php": "PHP",
    ".html": "HTML", ".css": "CSS", ".scss": "SCSS",
    ".vue": "Vue", ".svelte": "Svelte",
    ".sql": "SQL", ".graphql": "GraphQL",
    ".sh": "Shell", ".bash": "Bash",
    ".yaml": "YAML", ".yml": "YAML", ".json": "JSON",
    ".md": "Markdown", ".mdx": "MDX", ".prisma": "Prisma",
}

# ─── Helpers ──────────────────────────────────────────────────────────────────

def should_ignore(path: Path) -> bool:
    for part in path.parts:
        if part in IGNORE_DIRS or part.endswith(".egg-info"):
            return True
    return path.suffix in IGNORE_EXTENSIONS

def is_binary(path: Path) -> bool:
    return path.suffix.lower() in BINARY_EXTENSIONS

def read_file(path: Path) -> str | None:
    try:
        return path.read_text(encoding="utf-8", errors="ignore")
    except Exception:
        return None

def file_md5(path: Path) -> str:
    try:
        h = hashlib.md5()
        h.update(path.read_bytes())
        return h.hexdigest()
    except Exception:
        return ""

def count_lines(content: str) -> dict:
    lines = content.splitlines()
    total = len(lines)
    blank = sum(1 for l in lines if not l.strip())
    comment = sum(1 for l in lines if l.strip().startswith(("#", "//", "/*", "*", "<!--", "--")))
    return {"total": total, "blank": blank, "comment": comment, "code": total - blank - comment}

def run_git(args: list, cwd: Path) -> str:
    """Run a git command and return stdout, or empty string on error."""
    try:
        result = subprocess.run(
            ["git"] + args, cwd=str(cwd),
            capture_output=True, text=True, timeout=30
        )
        return result.stdout.strip()
    except Exception:
        return ""

# ─── Main Analyzer ────────────────────────────────────────────────────────────

class ProjectAnalyzer:
    def __init__(self, root: Path, output_dir: Path):
        self.root = root
        self.output_dir = output_dir
        self.output_dir.mkdir(parents=True, exist_ok=True)

        self.all_files: list[Path] = []
        self.stats = defaultdict(int)
        self.lang_counts = Counter()
        self.file_hashes = defaultdict(list)

        # General analysis
        self.frameworks = set()
        self.routes = []
        self.api_endpoints = []
        self.db_models = []
        self.components = []
        self.services = []
        self.controllers = []
        self.hooks = []
        self.middleware = []
        self.auth_patterns = []
        self.ai_integrations = []
        self.third_party = []
        self.env_vars = []
        self.env_files_found = []
        self.secrets_warnings = []
        self.todos = []
        self.dependencies = {}
        self.docker_info = {}
        self.ci_cd = []
        self.pages = []
        self.context_providers = []
        self.schemas = []
        self.line_stats = {"total": 0, "blank": 0, "comment": 0, "code": 0}

        # ── Deployment-specific ──
        self.binary_files_in_git: list[dict] = []   # HF blocker
        self.lfs_tracked_patterns: list[str] = []    # from .gitattributes
        self.lfs_files: list[str] = []               # from git lfs ls-files
        self.git_remotes: dict = {}                  # origin, hf, etc.
        self.git_branch: str = ""
        self.dockerfile_found: bool = False
        self.dockerfile_content: str = ""
        self.dockerfile_issues: list[str] = []
        self.app_py_found: bool = False
        self.app_py_content: str = ""
        self.server_entry: str = ""
        self.server_content: str = ""
        self.server_issues: list[str] = []
        self.cors_found: bool = False
        self.cors_origins: list[str] = []
        self.cors_issues: list[str] = []
        self.vite_config: dict = {}
        self.render_issues: list[str] = []
        self.hf_issues: list[str] = []
        self.redirects_file: bool = False
        self.axios_timeout: str = ""
        self.vite_env_files: list[str] = []
        self.api_base_url_configured: bool = False
        self.package_json_data: dict = {}
        self.client_package_json: dict = {}
        self.port_configured: bool = False
        self.static_serving_in_server: bool = False
        self.spa_fallback_in_server: bool = False
        self.gitattributes_content: str = ""
        self.untracked_binaries: list[str] = []     # binary files NOT covered by LFS

    # ── Walk ──────────────────────────────────────────────────────────────────

    def walk(self):
        print(f"  Scanning: {self.root}")
        for dirpath, dirnames, filenames in os.walk(self.root):
            dirnames[:] = [
                d for d in dirnames
                if d not in IGNORE_DIRS and not d.endswith(".egg-info")
            ]
            for fname in filenames:
                fpath = Path(dirpath) / fname
                if should_ignore(fpath):
                    continue
                self.all_files.append(fpath)
        print(f"  Found {len(self.all_files):,} files")

    # ── Git info ──────────────────────────────────────────────────────────────

    def collect_git_info(self):
        print("  Collecting Git info…")

        self.git_branch = run_git(["rev-parse", "--abbrev-ref", "HEAD"], self.root)

        remotes_raw = run_git(["remote", "-v"], self.root)
        for line in remotes_raw.splitlines():
            parts = line.split()
            if len(parts) >= 2 and "(fetch)" in line:
                name = parts[0]
                url = parts[1]
                self.git_remotes[name] = url

        # All tracked files in git history that are binaries
        all_tracked = run_git(["ls-files"], self.root)
        for path in all_tracked.splitlines():
            ext = Path(path).suffix
            if ext in HF_REJECTED_EXTENSIONS:
                self.binary_files_in_git.append({
                    "path": path,
                    "ext": ext,
                    "in_lfs": False,  # updated below
                })

        # LFS tracked files
        lfs_files_raw = run_git(["lfs", "ls-files"], self.root)
        lfs_paths = set()
        for line in lfs_files_raw.splitlines():
            parts = line.split(" ", 2)
            if len(parts) >= 3:
                lfs_paths.add(parts[2].strip())
                self.lfs_files.append(parts[2].strip())

        # Mark which binary files are already in LFS
        for entry in self.binary_files_in_git:
            if entry["path"] in lfs_paths:
                entry["in_lfs"] = True

        self.untracked_binaries = [
            e["path"] for e in self.binary_files_in_git if not e["in_lfs"]
        ]

        # .gitattributes
        ga_path = self.root / ".gitattributes"
        if ga_path.exists():
            self.gitattributes_content = ga_path.read_text(encoding="utf-8", errors="ignore")
            for line in self.gitattributes_content.splitlines():
                if "filter=lfs" in line:
                    pattern = line.split()[0]
                    self.lfs_tracked_patterns.append(pattern)

    # ── Analyse files ─────────────────────────────────────────────────────────

    def analyse_files(self):
        total = len(self.all_files)
        for i, fpath in enumerate(self.all_files, 1):
            if i % 500 == 0:
                print(f"  Analysed {i:,}/{total:,} files…")

            ext = fpath.suffix.lower()
            lang = LANG_MAP.get(ext, "Other")
            self.lang_counts[lang] += 1
            self.stats["total_files"] += 1
            size = fpath.stat().st_size
            self.stats["total_bytes"] += size

            if is_binary(fpath):
                self.stats["binary_files"] += 1
                if size > 1_000_000:
                    self.secrets_warnings.append({
                        "type": "large_binary",
                        "file": str(fpath.relative_to(self.root)),
                        "size_mb": round(size / 1e6, 2)
                    })
                continue

            content = read_file(fpath)
            if content is None:
                continue

            ls = count_lines(content)
            for k, v in ls.items():
                self.line_stats[k] += v

            h = file_md5(fpath)
            if h:
                self.file_hashes[h].append(str(fpath.relative_to(self.root)))

            rel = fpath.relative_to(self.root)
            name = str(rel)

            # ── Deployment-specific file checks ──
            if fpath.name == "Dockerfile" or fpath.name.startswith("Dockerfile"):
                self.dockerfile_found = True
                self.dockerfile_content = content
                self._analyse_dockerfile(content, name)

            if fpath.name == "app.py":
                self.app_py_found = True
                self.app_py_content = content

            if fpath.name in ("server.js", "index.js") and "server" in name.lower():
                if not self.server_entry:
                    self.server_entry = name
                    self.server_content = content
                    self._analyse_server(content, name)

            if fpath.name == "vite.config.js" or fpath.name == "vite.config.ts":
                self._analyse_vite_config(content, name)

            if fpath.name == "_redirects":
                self.redirects_file = True

            if fpath.name.startswith(".env"):
                self.env_files_found.append(name)
                self._analyse_env(content, name)
                if "VITE_" in content:
                    self.vite_env_files.append(name)

            # ── Language dispatchers ──
            if ext in (".js", ".ts", ".jsx", ".tsx"):
                self._analyse_js(content, rel)
            elif ext == ".py":
                self._analyse_py(content, rel)
            elif ext in (".yaml", ".yml"):
                self._analyse_yaml(content, rel)
            elif ext == ".json":
                self._analyse_json_file(content, rel, fpath)
            elif ext == ".prisma":
                self._analyse_prisma(content, rel)
            elif ext == ".sql":
                self._analyse_sql(content, rel)

            self._check_secrets(content, rel)
            self._check_todos(content, rel)

    # ── Deployment file analysers ──────────────────────────────────────────────

    def _analyse_dockerfile(self, content: str, name: str):
        issues = []

        if "EXPOSE" not in content:
            issues.append("❌ No EXPOSE instruction — HF Spaces requires EXPOSE 7860")
        elif "7860" not in content:
            issues.append("⚠️  EXPOSE port is not 7860 — HF Spaces expects port 7860")
        else:
            pass  # good

        if "ENV PORT" not in content and "ENV PORT=" not in content:
            issues.append("⚠️  PORT env var not set in Dockerfile — add ENV PORT=7860")

        if "npm run build" in content or "vite build" in content:
            # Check if this is intentional (monorepo) or incorrect (backend-only)
            issues.append("ℹ️  Dockerfile runs Vite build — this is fine for monorepo deploy, but for backend-only HF Space remove the build step")

        if "AS builder" in content or "AS runner" in content:
            pass  # multi-stage: good
        elif "FROM node" in content:
            issues.append("⚠️  Single-stage Dockerfile — consider multi-stage to reduce image size")

        if "node server" not in content and "node index" not in content and "npm start" not in content:
            issues.append("❌ CMD does not appear to start a Node server — check CMD instruction")

        if not issues:
            issues.append("✅ Dockerfile looks correct")

        self.dockerfile_issues = issues

    def _analyse_server(self, content: str, name: str):
        issues = []

        # Port
        if "process.env.PORT" in content:
            self.port_configured = True
        else:
            issues.append("❌ Server does not read process.env.PORT — HF uses a dynamic port, hardcoding will break it")

        # Static file serving
        if "express.static" in content:
            self.static_serving_in_server = True
            # For backend-only HF deploy this is wrong
            issues.append("⚠️  express.static() found — if this is backend-only, REMOVE static serving (frontend is on Render)")

        # SPA fallback
        if "sendFile" in content and "index.html" in content:
            self.spa_fallback_in_server = True
            issues.append("⚠️  SPA catch-all route (sendFile index.html) found — REMOVE for backend-only HF deploy")

        # CORS
        if "cors" in content.lower():
            self.cors_found = True
            # Try to extract allowed origins
            for m in re.finditer(r'origin\s*[=:]\s*[\[\(]([^\]\)]+)[\]\)]', content):
                origins_raw = m.group(1)
                found = re.findall(r'["\']([^"\']+)["\']', origins_raw)
                self.cors_origins.extend(found)
            if not self.cors_origins:
                # single origin
                for m in re.finditer(r'origin\s*[=:]\s*["\']([^"\']+)["\']', content):
                    self.cors_origins.append(m.group(1))

            if not self.cors_origins:
                self.cors_issues.append("⚠️  CORS configured but no specific origins found — confirm it allows your Render URL")
            else:
                has_render = any("render.com" in o or "onrender.com" in o for o in self.cors_origins)
                has_localhost = any("localhost" in o for o in self.cors_origins)
                has_wildcard = any(o == "*" for o in self.cors_origins)
                if has_wildcard:
                    self.cors_issues.append("⚠️  CORS origin is '*' (wildcard) — works but insecure for production; restrict to your Render URL")
                elif not has_render:
                    self.cors_issues.append("❌ CORS does not include a Render URL — your frontend will get CORS errors in production")
                if not has_localhost:
                    self.cors_issues.append("⚠️  CORS does not include localhost — local development will have CORS errors")
        else:
            self.cors_issues.append("❌ No CORS middleware found in server — the Render frontend will be blocked by CORS")

        # Express routes
        for m in re.finditer(r"""(?:router|app)\.(get|post|put|patch|delete|use)\s*\(\s*['"`]([^'"`]+)['"`]""", content):
            self.routes.append({"method": m.group(1).upper(), "path": m.group(2), "file": name})

        if not issues:
            issues.append("✅ Server entry looks correct")

        self.server_issues = issues

    def _analyse_vite_config(self, content: str, name: str):
        self.vite_config["file"] = name
        if "proxy" in content:
            self.vite_config["has_proxy"] = True
            for m in re.finditer(r'["\'](/api[^"\']*)["\']', content):
                self.vite_config.setdefault("proxy_paths", []).append(m.group(1))
        else:
            self.vite_config["has_proxy"] = False

    # ── JS/TS/JSX/TSX ─────────────────────────────────────────────────────────

    def _analyse_js(self, content: str, rel: Path):
        name = str(rel)

        # Frameworks
        fw_map = {
            "react": "React", "express": "Express.js", "mongoose": "Mongoose/MongoDB",
            "socket.io": "Socket.io", "tailwind": "Tailwind CSS", "redux": "Redux",
            "firebase": "Firebase", "openai": "OpenAI", "groq": "Groq AI",
            "anthropic": "Anthropic Claude", "langchain": "LangChain",
            "stripe": "Stripe", "twilio": "Twilio", "nodemailer": "Nodemailer",
            "emailjs": "EmailJS", "prisma": "Prisma ORM", "typeorm": "TypeORM",
            "zustand": "Zustand", "react-query": "React Query",
        }
        content_lower = content.lower()
        for keyword, framework in fw_map.items():
            if keyword in content_lower:
                self.frameworks.add(framework)
                if keyword in ("firebase", "stripe", "twilio", "nodemailer", "emailjs"):
                    self.third_party.append({"service": framework, "file": name})
                if keyword in ("openai", "groq", "anthropic", "langchain"):
                    self.ai_integrations.append({"type": framework, "file": name})

        # Auth
        if "jwt" in content_lower or "jsonwebtoken" in content_lower:
            self.auth_patterns.append({"type": "JWT", "file": name})
        if "bcrypt" in content_lower:
            self.auth_patterns.append({"type": "Password Hashing (bcrypt)", "file": name})
        if "passport" in content_lower:
            self.auth_patterns.append({"type": "Passport.js", "file": name})
        if "role" in content_lower and "admin" in content_lower:
            self.auth_patterns.append({"type": "RBAC", "file": name})

        # Express routes
        for pat in [
            r"""router\.(get|post|put|patch|delete|use)\s*\(\s*['"`]([^'"`]+)['"`]""",
            r"""app\.(get|post|put|patch|delete|use)\s*\(\s*['"`]([^'"`]+)['"`]""",
        ]:
            for m in re.finditer(pat, content):
                self.routes.append({"method": m.group(1).upper(), "path": m.group(2), "file": name})

        # API endpoint calls (client-side)
        for pat in [
            r"""(?:fetch|axios\.(?:get|post|put|patch|delete))\s*\(\s*['"`]([^'"`]+)['"`]""",
            r"""api\.(get|post|put|patch|delete)\s*\(\s*['"`]([^'"`]+)['"`]""",
        ]:
            for m in re.finditer(pat, content):
                ep = m.group(1) if len(m.groups()) == 1 else m.group(2)
                if ep.startswith("/") or ep.startswith("http"):
                    self.api_endpoints.append({"endpoint": ep, "file": name})

        # Axios timeout detection
        if "axios.create" in content and "timeout" in content:
            for m in re.finditer(r'timeout\s*[=:]\s*(\d+)', content):
                self.axios_timeout = m.group(1)

        # VITE_API_URL usage
        if "VITE_API_URL" in content or "import.meta.env" in content:
            self.api_base_url_configured = True

        # React components / pages / hooks
        for m in re.finditer(r"""(?:export\s+(?:default\s+)?function|const)\s+([A-Z][A-Za-z0-9]+)\s*[=\(]""", content):
            cname = m.group(1)
            entry = {"name": cname, "file": name}
            if "page" in name.lower() or "Page" in cname:
                self.pages.append(entry)
            elif "context" in name.lower() or "Provider" in cname:
                self.context_providers.append(entry)
            elif cname.startswith("use") and len(cname) > 3:
                self.hooks.append(entry)
            elif "middleware" in name.lower():
                self.middleware.append(entry)
            elif "controller" in name.lower():
                self.controllers.append(entry)
            elif "service" in name.lower():
                self.services.append(entry)
            else:
                self.components.append(entry)

    # ── Python ────────────────────────────────────────────────────────────────

    def _analyse_py(self, content: str, rel: Path):
        name = str(rel)
        for kw, fw in [
            ("django", "Django"), ("flask", "Flask"), ("fastapi", "FastAPI"),
            ("sqlalchemy", "SQLAlchemy"), ("openai", "OpenAI"),
            ("groq", "Groq AI"), ("anthropic", "Anthropic Claude"),
        ]:
            if kw in content.lower():
                self.frameworks.add(fw)

        for m in re.finditer(r'@(?:app|router)\.(get|post|put|patch|delete)\s*\(\s*[\'"]([^\'"]+)[\'"]', content):
            self.routes.append({"method": m.group(1).upper(), "path": m.group(2), "file": name})

        try:
            tree = ast.parse(content)
            for node in ast.walk(tree):
                if isinstance(node, ast.ClassDef):
                    cname = node.name
                    low = cname.lower()
                    entry = {"name": cname, "file": name}
                    if "model" in low or "schema" in low:
                        self.db_models.append(entry)
                    elif "service" in low:
                        self.services.append(entry)
                    elif "controller" in low or "view" in low:
                        self.controllers.append(entry)
                    else:
                        self.components.append(entry)
        except SyntaxError:
            pass

    # ── YAML ──────────────────────────────────────────────────────────────────

    def _analyse_yaml(self, content: str, rel: Path):
        name = str(rel)
        if ".github" in name or "github/workflows" in name:
            self.ci_cd.append({"type": "GitHub Actions", "file": name})
        if "docker" in name.lower():
            self.docker_info[name] = "Docker config"
        if "kubernetes" in content.lower() or "k8s" in content.lower():
            self.ci_cd.append({"type": "Kubernetes", "file": name})

    # ── JSON files ────────────────────────────────────────────────────────────

    def _analyse_json_file(self, content: str, rel: Path, fpath: Path):
        name = str(rel)
        fname = fpath.name
        if fname == "package.json":
            try:
                data = json.loads(content)
                deps = {**data.get("dependencies", {}), **data.get("devDependencies", {})}
                self.dependencies[name] = deps
                # Detect frameworks
                fw_deps = {
                    "react": "React", "express": "Express.js",
                    "mongoose": "Mongoose/MongoDB", "socket.io": "Socket.io",
                    "tailwindcss": "Tailwind CSS", "firebase": "Firebase",
                    "groq-sdk": "Groq AI", "openai": "OpenAI",
                    "@emailjs/browser": "EmailJS",
                    "nodemailer": "Nodemailer", "twilio": "Twilio",
                    "cors": "CORS middleware", "dotenv": "dotenv",
                    "jsonwebtoken": "JWT Auth", "bcryptjs": "bcryptjs",
                }
                for dep, fw in fw_deps.items():
                    if dep in deps:
                        self.frameworks.add(fw)

                # Track which package.json is which
                if "client" in name.lower():
                    self.client_package_json = data
                else:
                    self.package_json_data = data

                # Check scripts
                scripts = data.get("scripts", {})
                if "start" in scripts:
                    start_script = scripts["start"]
                    if "node" in start_script:
                        self.server_entry = self.server_entry or start_script
            except json.JSONDecodeError:
                pass

    # ── .env files ────────────────────────────────────────────────────────────

    def _analyse_env(self, content: str, rel: Path):
        name = str(rel)
        for line in content.splitlines():
            line = line.strip()
            if not line or line.startswith("#"):
                continue
            if "=" in line:
                key = line.split("=", 1)[0].strip()
                val = line.split("=", 1)[1].strip()
                self.env_vars.append({"key": key, "file": name, "has_value": bool(val and val not in ('""', "''", ""))})
                if val and val not in ("", '""', "''", "your_key_here", "changeme", "xxx") and len(val) > 8:
                    if any(kw in key.upper() for kw in ("SECRET", "PASSWORD", "API_KEY", "TOKEN", "PRIVATE")):
                        self.secrets_warnings.append({
                            "type": "potential_secret_in_env",
                            "key": key, "file": name
                        })

    # ── Prisma ────────────────────────────────────────────────────────────────

    def _analyse_prisma(self, content: str, rel: Path):
        name = str(rel)
        self.frameworks.add("Prisma ORM")
        for m in re.finditer(r'model\s+(\w+)\s*\{', content):
            self.db_models.append({"name": m.group(1), "file": name, "type": "Prisma Model"})
        for m in re.finditer(r'enum\s+(\w+)\s*\{', content):
            self.schemas.append({"name": m.group(1), "file": name, "type": "Prisma Enum"})

    # ── SQL ───────────────────────────────────────────────────────────────────

    def _analyse_sql(self, content: str, rel: Path):
        name = str(rel)
        self.frameworks.add("SQL Database")
        for m in re.finditer(r'CREATE\s+TABLE\s+(?:IF\s+NOT\s+EXISTS\s+)?["`]?(\w+)["`]?', content, re.IGNORECASE):
            self.db_models.append({"name": m.group(1), "file": name, "type": "SQL Table"})

    # ── Secrets & TODOs ───────────────────────────────────────────────────────

    _SECRET_PATTERNS = [
        (r'(?i)(api[_-]?key|apikey)\s*[=:]\s*["\']([A-Za-z0-9_\-]{20,})["\']', "API Key"),
        (r'(?i)(secret|password|passwd)\s*[=:]\s*["\']([^"\']{8,})["\']', "Password/Secret"),
        (r'sk-[A-Za-z0-9]{20,}', "OpenAI Key"),
        (r'AKIA[0-9A-Z]{16}', "AWS Access Key"),
        (r'ghp_[A-Za-z0-9]{36}', "GitHub Token"),
        (r'hf_[A-Za-z0-9]{30,}', "HuggingFace Token ⚠️ NEVER commit this"),
    ]

    def _check_secrets(self, content: str, rel: Path):
        if "example" in str(rel).lower():
            return
        for pat, label in self._SECRET_PATTERNS:
            for m in re.finditer(pat, content):
                self.secrets_warnings.append({
                    "type": label, "file": str(rel),
                    "match_preview": m.group(0)[:40] + "…",
                })

    def _check_todos(self, content: str, rel: Path):
        for i, line in enumerate(content.splitlines(), 1):
            if re.search(r'\b(TODO|FIXME|HACK|BUG|XXX)\b', line):
                self.todos.append({
                    "file": str(rel), "line": i,
                    "text": line.strip()[:120],
                })

    # ── Post-analysis: deployment checks ─────────────────────────────────────

    def run_deployment_checks(self):
        print("  Running deployment checks…")

        # ── Render checks ──
        # 1. _redirects for SPA
        if not self.redirects_file:
            self.render_issues.append(
                "❌ No client/public/_redirects file — React Router will 404 on page refresh. "
                "Create client/public/_redirects with:  /*  /index.html  200"
            )
        else:
            self.render_issues.append("✅ _redirects file found — SPA routing will work on Render")

        # 2. VITE_API_URL
        if not self.api_base_url_configured:
            self.render_issues.append(
                "❌ VITE_API_URL not detected in code — ensure axios.js reads import.meta.env.VITE_API_URL "
                "and add VITE_API_URL=https://lupao-portfolio.hf.space to Render env vars"
            )
        else:
            self.render_issues.append("✅ VITE_API_URL / import.meta.env usage detected in code")

        # 3. Check env.production exists
        prod_env = any(".env.production" in f for f in self.env_files_found)
        if not prod_env:
            self.render_issues.append(
                "⚠️  No client/.env.production found — you'll need to set VITE_API_URL "
                "as an environment variable on Render instead (Settings → Environment)"
            )
        else:
            self.render_issues.append("✅ .env.production file found")

        # ── HF checks ──
        # 1. Binary files not in LFS
        if self.untracked_binaries:
            self.hf_issues.append(
                f"❌ {len(self.untracked_binaries)} binary file(s) in Git history NOT tracked by LFS — "
                f"this is blocking your HF push. Run: git lfs migrate import "
                f"--include=\"*.jpg,*.jpeg,*.mp4,*.png,*.gif,*.webp\" --include-ref=refs/heads/main"
            )
        elif self.binary_files_in_git:
            self.hf_issues.append(
                f"✅ All {len(self.binary_files_in_git)} binary file(s) are LFS-tracked"
            )
        else:
            self.hf_issues.append("✅ No binary files found in Git index")

        # 2. Dockerfile
        if not self.dockerfile_found:
            self.hf_issues.append(
                "❌ No Dockerfile found — HF Docker Spaces requires a Dockerfile at project root"
            )
        else:
            self.hf_issues.append("✅ Dockerfile found")
            self.hf_issues.extend(self.dockerfile_issues)

        # 3. PORT env var
        if not self.port_configured:
            self.hf_issues.append(
                "❌ Server does not use process.env.PORT — HF injects the port dynamically. "
                "Change your server listen call to: app.listen(process.env.PORT || 7860)"
            )
        else:
            self.hf_issues.append("✅ process.env.PORT detected in server")

        # 4. CORS
        if not self.cors_found:
            self.hf_issues.append(
                "❌ No CORS middleware detected — install cors package and configure it to "
                "allow your Render frontend URL"
            )
        else:
            self.hf_issues.append("✅ CORS middleware found")
            if self.cors_origins:
                self.hf_issues.append(f"   Allowed origins detected: {', '.join(self.cors_origins)}")
            self.hf_issues.extend(self.cors_issues)

        # 5. Static serving (should NOT be in backend-only deploy)
        if self.static_serving_in_server:
            self.hf_issues.append(
                "⚠️  express.static() in server.js — if deploying backend-only to HF, "
                "remove this. The frontend is served by Render, not HF."
            )

        if self.spa_fallback_in_server:
            self.hf_issues.append(
                "⚠️  SPA catch-all route (res.sendFile index.html) in server.js — "
                "remove this for backend-only HF deploy."
            )

        # 6. HF remotes
        if "hf" not in self.git_remotes:
            self.hf_issues.append(
                "⚠️  No 'hf' git remote found — add it with: "
                "git remote add hf https://huggingface.co/spaces/Lupao/portfolio.git"
            )
        else:
            self.hf_issues.append(f"✅ HF remote configured: {self.git_remotes['hf']}")

        # 7. Axios timeout
        if self.axios_timeout:
            timeout_ms = int(self.axios_timeout)
            if timeout_ms < 15000:
                self.hf_issues.append(
                    f"⚠️  Axios timeout is {timeout_ms}ms — HF Spaces cold start takes ~20-30s. "
                    f"Increase to at least 30000ms in axios.js"
                )
            else:
                self.hf_issues.append(f"✅ Axios timeout is {timeout_ms}ms — sufficient for HF cold starts")
        else:
            self.hf_issues.append(
                "⚠️  Axios timeout not detected — add timeout: 30000 to your axios.create() call "
                "to handle HF Spaces cold starts gracefully"
            )

    # ── Tree ──────────────────────────────────────────────────────────────────

    def build_tree(self) -> str:
        lines = [str(self.root.name) + "/"]
        seen_dirs: set = set()

        def _walk(path: Path, prefix: str, depth: int):
            if depth > 6:
                return
            try:
                items = sorted(path.iterdir(), key=lambda p: (p.is_file(), p.name.lower()))
            except PermissionError:
                return
            dirs = [p for p in items if p.is_dir() and p.name not in IGNORE_DIRS]
            files = [p for p in items if p.is_file() and p.suffix not in IGNORE_EXTENSIONS]
            entries = dirs + files[:20]
            for idx, entry in enumerate(entries):
                connector = "└── " if idx == len(entries) - 1 else "├── "
                lines.append(prefix + connector + entry.name + ("/" if entry.is_dir() else ""))
                if entry.is_dir() and str(entry) not in seen_dirs:
                    seen_dirs.add(str(entry))
                    extension = "    " if idx == len(entries) - 1 else "│   "
                    _walk(entry, prefix + extension, depth + 1)
            if len(files) > 20:
                lines.append(prefix + f"    … and {len(files)-20} more files")

        _walk(self.root, "", 0)
        return "\n".join(lines)

    # ── Output generators ─────────────────────────────────────────────────────

    def _dedupe(self, lst: list, key="name") -> list:
        seen = set()
        result = []
        for item in lst:
            k = item.get(key, str(item))
            if k not in seen:
                seen.add(k)
                result.append(item)
        return result

    def generate_outputs(self):
        print("\n  Writing output files…")

        duplicates = [paths for paths in self.file_hashes.values() if len(paths) > 1]

        sized = []
        for f in self.all_files:
            try:
                sized.append((f.stat().st_size, str(f.relative_to(self.root))))
            except Exception:
                pass
        largest = sorted(sized, reverse=True)[:20]

        ext_counts = Counter(f.suffix.lower() for f in self.all_files if f.suffix)

        tree = self.build_tree()
        (self.output_dir / "project_tree.txt").write_text(tree, encoding="utf-8")

        stats_data = {
            "total_files": self.stats["total_files"],
            "binary_files": self.stats["binary_files"],
            "total_size_mb": round(self.stats["total_bytes"] / 1e6, 2),
            "lines": self.line_stats,
            "comment_percentage": round(self.line_stats["comment"] / max(self.line_stats["total"], 1) * 100, 1),
            "languages": dict(self.lang_counts.most_common()),
            "extensions": dict(ext_counts.most_common(30)),
            "largest_files": [{"size_kb": round(s / 1024, 1), "file": f} for s, f in largest],
            "duplicate_file_groups": duplicates[:20],
            "todo_count": len(self.todos),
        }
        self._write_json("statistics.json", stats_data)

        routes_deduped = list({(r["method"], r["path"]): r for r in self.routes}.values())
        eps_deduped = list({e["endpoint"]: e for e in self.api_endpoints}.values())

        self._write_json("routes.json", routes_deduped)
        self._write_json("api_endpoints.json", eps_deduped)
        self._write_json("dependencies.json", self.dependencies)
        self._write_json("database_models.json", {"models": self._dedupe(self.db_models), "schemas": self._dedupe(self.schemas)})
        self._write_json("frontend_components.json", {
            "pages": self._dedupe(self.pages, "file"),
            "components": self._dedupe(self.components)[:200],
            "context_providers": self._dedupe(self.context_providers),
            "hooks": self._dedupe(self.hooks),
        })

        # The main files
        self._write_deployment_report(tree, stats_data, routes_deduped, eps_deduped)
        self._write_llm_context(tree, stats_data, routes_deduped, eps_deduped)

        print(f"\n  ✅ Analysis complete → {self.output_dir}/")

    def _write_json(self, fname: str, data):
        (self.output_dir / fname).write_text(json.dumps(data, indent=2, default=str), encoding="utf-8")

    # ── DEPLOYMENT REPORT (the key new file) ──────────────────────────────────

    def _write_deployment_report(self, tree: str, stats: dict, routes: list, endpoints: list):
        ts = datetime.now().strftime("%Y-%m-%d %H:%M")
        lines = [
            f"# Deployment Report — {self.root.name}",
            f"_Generated: {ts}_",
            "",
            "> **Setup:** Render (React frontend static site) + Hugging Face Spaces (Express backend Docker)",
            "",
            "---",
            "",
            "## 🚦 Quick Status",
            "",
        ]

        # Count issues
        hf_errors = sum(1 for i in self.hf_issues if i.startswith("❌"))
        hf_warns  = sum(1 for i in self.hf_issues if i.startswith("⚠️"))
        r_errors  = sum(1 for i in self.render_issues if i.startswith("❌"))
        r_warns   = sum(1 for i in self.render_issues if i.startswith("⚠️"))

        lines += [
            f"| Target | Errors | Warnings | Status |",
            f"|--------|--------|----------|--------|",
            f"| Hugging Face (backend) | {hf_errors} | {hf_warns} | {'✅ Ready' if hf_errors == 0 else '❌ Needs fixes'} |",
            f"| Render (frontend) | {r_errors} | {r_warns} | {'✅ Ready' if r_errors == 0 else '❌ Needs fixes'} |",
            "",
        ]

        # ── GIT / LFS section ──
        lines += [
            "---",
            "",
            "## 1️⃣  Git & LFS Status (HF Push Blocker)",
            "",
            f"- **Branch:** `{self.git_branch or 'unknown'}`",
            f"- **Remotes:**",
        ]
        if self.git_remotes:
            for name, url in self.git_remotes.items():
                lines.append(f"  - `{name}` → `{url}`")
        else:
            lines.append("  - ⚠️  No git remotes found (run script from inside the git repo)")

        lines += [
            "",
            f"### LFS Tracking Patterns (from .gitattributes)",
        ]
        if self.lfs_tracked_patterns:
            for p in self.lfs_tracked_patterns:
                lines.append(f"  - `{p}`")
        else:
            lines.append("  - ❌ No LFS patterns found in .gitattributes")

        lines += [
            "",
            f"### Binary Files in Git Index",
            f"Total binary files tracked by git: **{len(self.binary_files_in_git)}**",
            f"Already in LFS: **{len([e for e in self.binary_files_in_git if e['in_lfs']])}**",
            f"NOT in LFS (🔴 HF will reject): **{len(self.untracked_binaries)}**",
            "",
        ]
        if self.untracked_binaries:
            lines.append("**Files blocking your HF push:**")
            lines.append("```")
            for p in self.untracked_binaries[:30]:
                lines.append(p)
            if len(self.untracked_binaries) > 30:
                lines.append(f"… and {len(self.untracked_binaries)-30} more")
            lines.append("```")
            lines += [
                "",
                "**Fix command:**",
                "```bash",
                "# Step 1: migrate ALL binary history",
                "git lfs migrate import \\",
                f'  --include="{",".join(set(Path(p).suffix for p in self.untracked_binaries))}" \\',
                "  --include-ref=refs/heads/main",
                "",
                "# Step 2: verify",
                "git lfs ls-files",
                "",
                "# Step 3: clean up",
                "git reflog expire --expire=now --all",
                "git gc --prune=now --aggressive",
                "",
                "# Step 4: push LFS objects",
                "git lfs push hf --all",
                "",
                "# Step 5: force push",
                "git push --force hf main",
                "```",
            ]
        else:
            lines.append("✅ **No untracked binaries — LFS is configured correctly.**")

        # ── Hugging Face section ──
        lines += [
            "",
            "---",
            "",
            "## 2️⃣  Hugging Face Spaces (Backend)",
            "",
            "### Dockerfile",
        ]
        if self.dockerfile_found:
            lines.append("```dockerfile")
            lines.append(self.dockerfile_content[:2000])
            if len(self.dockerfile_content) > 2000:
                lines.append("… (truncated)")
            lines.append("```")
        else:
            lines.append("❌ **No Dockerfile found.**")
            lines += [
                "",
                "**Create `Dockerfile` at project root:**",
                "```dockerfile",
                "FROM node:20-alpine",
                "WORKDIR /app",
                "COPY package*.json ./",
                "RUN npm ci --omit=dev",
                "COPY server ./server",
                "EXPOSE 7860",
                "ENV PORT=7860",
                'CMD ["node", "server/index.js"]',
                "```",
            ]

        lines += ["", "### Dockerfile Issues"]
        for issue in self.dockerfile_issues:
            lines.append(f"- {issue}")

        lines += ["", "### Server Entry (`" + (self.server_entry or "not found") + "`)"]
        lines += ["", "### Server Issues"]
        for issue in self.server_issues:
            lines.append(f"- {issue}")

        lines += ["", "### CORS Configuration"]
        if self.cors_found:
            lines.append(f"- CORS is configured")
            if self.cors_origins:
                lines.append(f"- Allowed origins: `{', '.join(self.cors_origins)}`")
        else:
            lines.append("- ❌ No CORS found")
        for issue in self.cors_issues:
            lines.append(f"- {issue}")

        lines += ["", "### All HF Checks"]
        for issue in self.hf_issues:
            lines.append(f"- {issue}")

        # ── What server.js should look like ──
        lines += [
            "",
            "### ✅ Correct server/index.js for backend-only HF deploy",
            "",
            "```js",
            "import express from 'express';",
            "import cors from 'cors';",
            "",
            "const app = express();",
            "const PORT = process.env.PORT || 7860;",
            "",
            "app.use(express.json());",
            "app.use(cors({",
            "  origin: [",
            "    'https://your-app.onrender.com',  // ← your Render URL",
            "    'http://localhost:5173',",
            "  ],",
            "  credentials: true,",
            "}));",
            "",
            "// Your API routes",
            "// app.use('/api/posts', postsRouter);",
            "// app.use('/api/projects', projectsRouter);",
            "// app.use('/api/site-settings', settingsRouter);",
            "",
            "// Health check",
            "app.get('/api/health', (req, res) => res.json({ status: 'ok' }));",
            "",
            "// ❌ DO NOT include express.static or sendFile(index.html) here",
            "",
            "app.listen(PORT, () => console.log(`API running on port ${PORT}`));",
            "```",
        ]

        # ── Render section ──
        lines += [
            "",
            "---",
            "",
            "## 3️⃣  Render (Frontend Static Site)",
            "",
            "### Render Settings",
            "",
            "| Setting | Value |",
            "|---------|-------|",
            "| **Service type** | Static Site (free forever) |",
            "| **Root directory** | `client` |",
            "| **Build command** | `npm install && npm run build` |",
            "| **Publish directory** | `dist` |",
            "| **Environment variable** | `VITE_API_URL = https://lupao-portfolio.hf.space` |",
            "",
            "### Render Checks",
        ]
        for issue in self.render_issues:
            lines.append(f"- {issue}")

        lines += [
            "",
            "### Required: `client/public/_redirects`",
            "",
            "Create this file so React Router works on Render:",
            "```",
            "/*  /index.html  200",
            "```",
            "",
            "### Required: `client/.env.production`",
            "",
            "```env",
            "VITE_API_URL=https://lupao-portfolio.hf.space",
            "```",
            "",
            "Or set it as an Environment Variable on Render's dashboard instead.",
        ]

        # ── Environment variables ──
        lines += [
            "",
            "---",
            "",
            "## 4️⃣  Environment Variables Audit",
            "",
            "### Files found",
        ]
        if self.env_files_found:
            for f in self.env_files_found:
                lines.append(f"- `{f}`")
        else:
            lines.append("- ⚠️  No .env files found in project")

        lines += ["", "### All keys detected (values hidden)"]
        seen_keys = set()
        for ev in self.env_vars:
            k = ev["key"]
            if k not in seen_keys:
                seen_keys.add(k)
                has_val = "✅ has value" if ev.get("has_value") else "⚠️  empty"
                lines.append(f"- `{k}` ({has_val}) — `{ev['file']}`")

        lines += [
            "",
            "### Keys needed for deployment",
            "",
            "**On Hugging Face (set in Space Settings → Variables):**",
            "```",
            "MONGO_URI=mongodb+srv://...",
            "TOKEN_SECRET=your_jwt_secret_64chars",
            "PORT=7860",
            "```",
            "",
            "**On Render (set in Service → Environment):**",
            "```",
            "VITE_API_URL=https://lupao-portfolio.hf.space",
            "```",
        ]

        # ── API wiring audit ──
        lines += [
            "",
            "---",
            "",
            "## 5️⃣  API Wiring Audit",
            "",
            "### Backend routes defined",
        ]
        if routes:
            lines += ["| Method | Path | File |", "|--------|------|------|"]
            for r in routes[:50]:
                lines.append(f"| `{r['method']}` | `{r['path']}` | `{r.get('file','?')}` |")
        else:
            lines.append("- ⚠️  No backend routes detected via static analysis")

        lines += ["", "### Frontend API calls detected"]
        if endpoints:
            for ep in endpoints[:40]:
                lines.append(f"- `{ep['endpoint']}` — `{ep.get('file','?')}`")
        else:
            lines.append("- ⚠️  No frontend API calls detected")

        # ── Axios config ──
        lines += [
            "",
            "---",
            "",
            "## 6️⃣  Axios / HTTP Client Configuration",
            "",
            f"- **VITE_API_URL usage detected:** {'✅ Yes' if self.api_base_url_configured else '❌ No'}",
            f"- **Axios timeout detected:** {self.axios_timeout + 'ms' if self.axios_timeout else '❌ Not set'}",
            "",
        ]

        if not self.axios_timeout or (self.axios_timeout and int(self.axios_timeout) < 15000):
            lines += [
                "**Recommended axios.js config:**",
                "```js",
                "const api = axios.create({",
                "  baseURL: import.meta.env.VITE_API_URL",
                "    ? `${import.meta.env.VITE_API_URL}/api`",
                "    : '/api',",
                "  timeout: 30000,  // 30s — handles HF Spaces cold start",
                "  withCredentials: true,",
                "});",
                "```",
            ]

        # ── Security ──
        if self.secrets_warnings:
            lines += [
                "",
                "---",
                "",
                "## ⚠️  Security Warnings",
                "",
                "**Potential secrets found in committed files:**",
            ]
            for w in self.secrets_warnings[:20]:
                lines.append(f"- **{w['type']}** in `{w['file']}`")

        # ── Summary checklist ──
        lines += [
            "",
            "---",
            "",
            "## ✅ Deployment Checklist",
            "",
            "Copy this checklist and tick off each item:",
            "",
            "### Git / LFS",
            f"- [ ] Run `git lfs migrate import` to rewrite binary history" if self.untracked_binaries else "- [x] LFS is correctly configured",
            "- [ ] Run `git reflog expire` and `git gc` to clean old blobs" if self.untracked_binaries else "- [x] No cleanup needed",
            "- [ ] Run `git lfs push hf --all`" if self.untracked_binaries else "- [x] LFS objects already clean",
            "- [ ] Run `git push --force hf main`",
            "",
            "### Hugging Face Backend",
            f"- [{'x' if self.dockerfile_found else ' '}] Dockerfile exists at project root",
            f"- [{'x' if self.port_configured else ' '}] Server reads process.env.PORT",
            f"- [{'x' if self.cors_found else ' '}] CORS middleware installed and configured",
            "- [ ] CORS origins include your Render URL" if not any("render.com" in o or "onrender.com" in o for o in self.cors_origins) else "- [x] CORS includes Render URL",
            f"- [{'x' if not self.static_serving_in_server else ' '}] express.static() REMOVED from server (backend-only)",
            f"- [{'x' if not self.spa_fallback_in_server else ' '}] SPA catch-all route REMOVED from server",
            "- [ ] MONGO_URI set in HF Space settings",
            "- [ ] TOKEN_SECRET set in HF Space settings",
            "- [ ] Space type set to 'Docker' in HF settings",
            "",
            "### Render Frontend",
            f"- [{'x' if self.redirects_file else ' '}] client/public/_redirects file exists",
            f"- [{'x' if self.api_base_url_configured else ' '}] axios.js reads import.meta.env.VITE_API_URL",
            "- [ ] VITE_API_URL set to HF Space URL in Render env vars",
            "- [ ] Render service type is 'Static Site' (not Web Service)",
            "- [ ] Root directory is `client`, publish dir is `dist`",
            f"- [{'x' if self.axios_timeout and int(self.axios_timeout) >= 15000 else ' '}] Axios timeout ≥ 30000ms",
            "",
            "---",
            f"_Report generated by analyze_project.py · {ts}_",
        ]

        (self.output_dir / "DEPLOYMENT_REPORT.md").write_text("\n".join(lines), encoding="utf-8")

    # ── LLM context (general) ─────────────────────────────────────────────────

    def _write_llm_context(self, tree: str, stats: dict, routes: list, endpoints: list):
        ts = datetime.now().strftime("%Y-%m-%d %H:%M")
        lines = [
            f"# LLM Context — {self.root.name}",
            f"_Generated: {ts}_",
            "",
            "> Paste this file into Claude, ChatGPT, or another AI to give instant full project context.",
            "",
            "---",
            "",
            "## 1. Project Identity",
            f"- **Name**: {self.root.name}",
            f"- **Analysed**: {ts}",
            f"- **Git branch**: `{self.git_branch or 'unknown'}`",
            f"- **Deployment target**: Render (frontend) + Hugging Face Spaces (backend)",
            "",
            "## 2. Technology Stack",
        ]
        for fw in sorted(self.frameworks):
            lines.append(f"- {fw}")

        lines += [
            "",
            "## 3. Scale",
            f"| Metric | Value |",
            f"|--------|-------|",
            f"| Files | {stats['total_files']:,} |",
            f"| Size | {stats['total_size_mb']} MB |",
            f"| Lines of Code | {stats['lines']['code']:,} |",
            f"| Binary Files | {stats['binary_files']} |",
            "",
            "## 4. Directory Tree",
            "```",
            tree[:6000],
        ]
        if len(tree) > 6000:
            lines.append("… (see project_tree.txt)")
        lines.append("```")

        lines += [
            "",
            "## 5. Backend Routes",
        ]
        if routes:
            lines += ["| Method | Path | File |", "|--------|------|------|"]
            for r in routes[:60]:
                lines.append(f"| `{r['method']}` | `{r['path']}` | `{r.get('file','?')}` |")
        else:
            lines.append("_None detected_")

        lines += ["", "## 6. Frontend API Calls"]
        for ep in endpoints[:40]:
            lines.append(f"- `{ep['endpoint']}` — `{ep.get('file','?')}`")

        lines += [
            "",
            "## 7. Pages & Components",
            f"- Pages: {len(self.pages)}",
            f"- Components: {len(self.components)}",
            f"- Hooks: {len(self.hooks)}",
            f"- Context Providers: {len(self.context_providers)}",
        ]
        for p in self.pages[:30]:
            lines.append(f"  - `{p.get('file', p.get('name', '?'))}`")

        lines += [
            "",
            "## 8. Auth & Security",
        ]
        for a in self._dedupe(self.auth_patterns, "type"):
            lines.append(f"- {a['type']}")

        lines += [
            "",
            "## 9. Environment Variables (keys only)",
        ]
        seen = set()
        for ev in self.env_vars:
            if ev["key"] not in seen:
                seen.add(ev["key"])
                lines.append(f"- `{ev['key']}`")

        lines += [
            "",
            "## 10. Deployment Status",
            "",
            "### HF Issues",
        ]
        for i in self.hf_issues:
            lines.append(f"- {i}")

        lines += ["", "### Render Issues"]
        for i in self.render_issues:
            lines.append(f"- {i}")

        lines += [
            "",
            "## 11. Git LFS",
            f"- Binary files in git: {len(self.binary_files_in_git)}",
            f"- Untracked binaries (HF blocker): {len(self.untracked_binaries)}",
        ]
        for p in self.untracked_binaries[:20]:
            lines.append(f"  - `{p}`")

        lines += [
            "",
            "## 12. AI / Third-party",
        ]
        for ai in self._dedupe(self.ai_integrations, "type"):
            lines.append(f"- AI: {ai['type']} — `{ai.get('file','?')}`")
        for tp in self._dedupe(self.third_party, "service"):
            lines.append(f"- Service: {tp['service']} — `{tp.get('file','?')}`")

        (self.output_dir / "llm_context.md").write_text("\n".join(lines), encoding="utf-8")

    # ── Main entry ─────────────────────────────────────────────────────────────

    def run(self):
        t0 = time.time()
        print(f"\n{'='*60}")
        print(f"  Project Analyzer — Deployment Edition")
        print(f"{'='*60}")
        print(f"  Target : {self.root}")
        print(f"  Output : {self.output_dir}")
        print(f"{'='*60}\n")

        print("[ 1/5 ] Walking directory tree…")
        self.walk()

        print("\n[ 2/5 ] Collecting Git info…")
        self.collect_git_info()

        print("\n[ 3/5 ] Analysing files…")
        self.analyse_files()

        print("\n[ 4/5 ] Running deployment checks…")
        self.run_deployment_checks()

        print("\n[ 5/5 ] Generating reports…")
        self.generate_outputs()

        elapsed = time.time() - t0
        print(f"\n{'='*60}")
        print(f"  Done in {elapsed:.1f}s")
        print(f"{'='*60}")
        print(f"\n  Output files:")
        for f in sorted(self.output_dir.iterdir()):
            size = f.stat().st_size
            print(f"    {f.name:<40} {size/1024:>7.1f} KB")
        print(f"\n  ⭐  START HERE: {self.output_dir}/DEPLOYMENT_REPORT.md")
        print(f"  📋  LLM CONTEXT: {self.output_dir}/llm_context.md")
        print()


# ─── CLI ─────────────────────────────────────────────────────────────────────

def main():
    parser = argparse.ArgumentParser(
        description="Analyze project + generate Render/HuggingFace deployment report.",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  python analyze_project.py .
  python analyze_project.py /path/to/project
  python analyze_project.py . --output my_analysis

After running, share DEPLOYMENT_REPORT.md and llm_context.md for AI-assisted debugging.
        """
    )
    parser.add_argument("project_path", nargs="?", default=".", help="Project root (default: current directory)")
    parser.add_argument("--output", "-o", default="analysis", help="Output directory name (default: analysis)")
    args = parser.parse_args()

    root = Path(args.project_path).resolve()
    if not root.exists():
        print(f"Error: path does not exist: {root}", file=sys.stderr)
        sys.exit(1)
    if not root.is_dir():
        print(f"Error: not a directory: {root}", file=sys.stderr)
        sys.exit(1)

    output_dir = root / args.output
    analyzer = ProjectAnalyzer(root, output_dir)
    analyzer.run()


if __name__ == "__main__":
    main()
