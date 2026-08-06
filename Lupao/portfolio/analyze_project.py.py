#!/usr/bin/env python3
"""
Project Analyzer - Comprehensive codebase scanner
Usage: python analyze_project.py [project_path] [--output analysis]
"""

import os
import sys
import json
import re
import ast
import hashlib
import argparse
import time
from pathlib import Path
from collections import defaultdict, Counter
from datetime import datetime

# ─── Configuration ────────────────────────────────────────────────────────────

IGNORE_DIRS = {
    "node_modules", ".git", "dist", "build", ".next", "out", "coverage",
    "__pycache__", ".pytest_cache", "venv", "env", ".env", ".venv",
    "vendor", ".idea", ".vscode", "tmp", "temp", "cache", ".cache",
    "eggs", ".eggs", "*.egg-info", "htmlcov", ".tox", ".mypy_cache",
    ".DS_Store", "Thumbs.db", "ios/Pods", "android/.gradle",
    ".dart_tool", ".pub-cache", "flutter_test",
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

LANG_MAP = {
    ".py": "Python", ".js": "JavaScript", ".ts": "TypeScript",
    ".jsx": "React JSX", ".tsx": "React TSX", ".dart": "Dart",
    ".java": "Java", ".kt": "Kotlin", ".swift": "Swift",
    ".go": "Go", ".rs": "Rust", ".cpp": "C++", ".c": "C",
    ".cs": "C#", ".rb": "Ruby", ".php": "PHP", ".scala": "Scala",
    ".html": "HTML", ".css": "CSS", ".scss": "SCSS", ".sass": "SASS",
    ".less": "LESS", ".vue": "Vue", ".svelte": "Svelte",
    ".sql": "SQL", ".graphql": "GraphQL", ".gql": "GraphQL",
    ".sh": "Shell", ".bash": "Bash", ".zsh": "Zsh", ".fish": "Fish",
    ".yaml": "YAML", ".yml": "YAML", ".json": "JSON", ".toml": "TOML",
    ".xml": "XML", ".md": "Markdown", ".mdx": "MDX",
    ".prisma": "Prisma", ".proto": "Protobuf",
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

# ─── Collectors ───────────────────────────────────────────────────────────────

class ProjectAnalyzer:
    def __init__(self, root: Path, output_dir: Path):
        self.root = root
        self.output_dir = output_dir
        self.output_dir.mkdir(parents=True, exist_ok=True)

        self.all_files: list[Path] = []
        self.stats = defaultdict(int)
        self.lang_counts = Counter()
        self.file_hashes = defaultdict(list)

        # Collected data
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
        self.secrets_warnings = []
        self.todos = []
        self.dependencies = {}
        self.docker_info = {}
        self.ci_cd = []
        self.pages = []
        self.context_providers = []
        self.migrations = []
        self.schemas = []
        self.line_stats = {"total": 0, "blank": 0, "comment": 0, "code": 0}

    # ── Walk ──────────────────────────────────────────────────────────────────

    def walk(self):
        print(f"  Scanning: {self.root}")
        for dirpath, dirnames, filenames in os.walk(self.root):
            # Prune ignored directories in-place
            dirnames[:] = [d for d in dirnames if d not in IGNORE_DIRS and not d.endswith(".egg-info")]
            for fname in filenames:
                fpath = Path(dirpath) / fname
                if should_ignore(fpath):
                    continue
                self.all_files.append(fpath)

        print(f"  Found {len(self.all_files):,} files")

    # ── Analyse each file ─────────────────────────────────────────────────────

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
                    self.secrets_warnings.append({"type": "large_binary", "file": str(fpath.relative_to(self.root)), "size_mb": round(size / 1e6, 2)})
                continue

            content = read_file(fpath)
            if content is None:
                continue

            ls = count_lines(content)
            for k, v in ls.items():
                self.line_stats[k] += v

            # Duplicate detection
            h = file_md5(fpath)
            if h:
                self.file_hashes[h].append(str(fpath.relative_to(self.root)))

            rel = fpath.relative_to(self.root)

            # Dispatch to language-specific extractors
            if ext in (".js", ".ts", ".jsx", ".tsx"):
                self._analyse_js(content, rel)
            elif ext == ".py":
                self._analyse_py(content, rel)
            elif ext == ".dart":
                self._analyse_dart(content, rel)
            elif ext in (".yaml", ".yml"):
                self._analyse_yaml(content, rel)
            elif ext == ".json":
                self._analyse_json_file(content, rel, fpath)
            elif ext in (".env",) or fpath.name.startswith(".env"):
                self._analyse_env(content, rel)
            elif ext == ".prisma":
                self._analyse_prisma(content, rel)
            elif ext == ".sql":
                self._analyse_sql(content, rel)
            elif ext in (".md", ".mdx"):
                self._analyse_markdown(content, rel)

            # Universal checks
            self._check_secrets(content, rel)
            self._check_todos(content, rel)

    # ── JS/TS/JSX/TSX ─────────────────────────────────────────────────────────

    def _analyse_js(self, content: str, rel: Path):
        name = str(rel)

        # Frameworks
        if "next" in content.lower() or "next/router" in content or "next/navigation" in content:
            self.frameworks.add("Next.js")
        if "react" in content.lower() and ("jsx" in name or "tsx" in name or "import React" in content or "from 'react'" in content):
            self.frameworks.add("React")
        if "express" in content.lower() and ("require('express')" in content or 'from "express"' in content or "from 'express'" in content):
            self.frameworks.add("Express.js")
        if "fastify" in content:
            self.frameworks.add("Fastify")
        if "nestjs" in content.lower() or "@nestjs" in content:
            self.frameworks.add("NestJS")
        if "socket.io" in content or "ws" in content.lower() and "WebSocket" in content:
            self.frameworks.add("WebSockets")
        if "prisma" in content.lower():
            self.frameworks.add("Prisma ORM")
        if "mongoose" in content:
            self.frameworks.add("Mongoose/MongoDB")
        if "typeorm" in content.lower():
            self.frameworks.add("TypeORM")
        if "sequelize" in content.lower():
            self.frameworks.add("Sequelize")
        if "tailwind" in content.lower():
            self.frameworks.add("Tailwind CSS")
        if "styled-components" in content or "emotion" in content:
            self.frameworks.add("CSS-in-JS")
        if "redux" in content.lower():
            self.frameworks.add("Redux")
        if "zustand" in content.lower():
            self.frameworks.add("Zustand")
        if "react-query" in content or "tanstack" in content.lower():
            self.frameworks.add("React Query / TanStack")
        if "graphql" in content.lower():
            self.frameworks.add("GraphQL")
        if "firebase" in content.lower():
            self.frameworks.add("Firebase")
            self.third_party.append({"service": "Firebase", "file": name})
        if "stripe" in content.lower():
            self.frameworks.add("Stripe")
            self.third_party.append({"service": "Stripe", "file": name})
        if "twilio" in content.lower():
            self.third_party.append({"service": "Twilio", "file": name})
        if "sendgrid" in content.lower() or "nodemailer" in content.lower():
            self.third_party.append({"service": "Email (SendGrid/Nodemailer)", "file": name})
        if "openai" in content.lower():
            self.frameworks.add("OpenAI")
            self.ai_integrations.append({"type": "OpenAI", "file": name})
        if "anthropic" in content.lower():
            self.frameworks.add("Anthropic Claude")
            self.ai_integrations.append({"type": "Anthropic Claude", "file": name})
        if "langchain" in content.lower():
            self.frameworks.add("LangChain")
            self.ai_integrations.append({"type": "LangChain", "file": name})
        if "tesseract" in content.lower() or "ocr" in content.lower():
            self.ai_integrations.append({"type": "OCR", "file": name})

        # Auth
        if "jwt" in content.lower() or "jsonwebtoken" in content.lower():
            self.auth_patterns.append({"type": "JWT", "file": name})
            self.frameworks.add("JWT Auth")
        if "bcrypt" in content.lower() or "argon2" in content.lower():
            self.auth_patterns.append({"type": "Password Hashing", "file": name})
        if "passport" in content.lower():
            self.auth_patterns.append({"type": "Passport.js", "file": name})
            self.frameworks.add("Passport.js")
        if "oauth" in content.lower():
            self.auth_patterns.append({"type": "OAuth", "file": name})
        if "role" in content.lower() and ("admin" in content.lower() or "rbac" in content.lower()):
            self.auth_patterns.append({"type": "RBAC", "file": name})

        # Express routes
        route_patterns = [
            r"""router\.(get|post|put|patch|delete|use)\s*\(\s*['"`]([^'"`]+)['"`]""",
            r"""app\.(get|post|put|patch|delete|use)\s*\(\s*['"`]([^'"`]+)['"`]""",
        ]
        for pat in route_patterns:
            for m in re.finditer(pat, content):
                self.routes.append({"method": m.group(1).upper(), "path": m.group(2), "file": name})

        # API endpoint calls (fetch/axios)
        api_call_patterns = [
            r"""(?:fetch|axios\.(?:get|post|put|patch|delete))\s*\(\s*['"`]([^'"`]+)['"`]""",
            r"""api\.(get|post|put|patch|delete)\s*\(\s*['"`]([^'"`]+)['"`]""",
        ]
        for pat in api_call_patterns:
            for m in re.finditer(pat, content):
                ep = m.group(1) if len(m.groups()) == 1 else m.group(2)
                if ep.startswith("/") or ep.startswith("http"):
                    self.api_endpoints.append({"endpoint": ep, "file": name})

        # React components
        comp_patterns = [
            r"""(?:export\s+(?:default\s+)?function|const)\s+([A-Z][A-Za-z0-9]+)\s*[=\(]""",
        ]
        for pat in comp_patterns:
            for m in re.finditer(pat, content):
                cname = m.group(1)
                if "tsx" in name or "jsx" in name or "return" in content:
                    entry = {"name": cname, "file": name}
                    # Classify
                    if "page" in name.lower() or "Page" in name:
                        self.pages.append(entry)
                    elif "context" in name.lower() or "Provider" in cname:
                        self.context_providers.append(entry)
                    elif "hook" in name.lower() or cname.startswith("use"):
                        self.hooks.append({"name": cname, "file": name})
                    elif "middleware" in name.lower():
                        self.middleware.append({"name": cname, "file": name})
                    elif "controller" in name.lower():
                        self.controllers.append({"name": cname, "file": name})
                    elif "service" in name.lower():
                        self.services.append({"name": cname, "file": name})
                    else:
                        self.components.append(entry)

        # Next.js pages
        if "pages/" in name or "app/" in name:
            if name.endswith((".tsx", ".jsx", ".js", ".ts")):
                self.pages.append({"path": name, "file": name})

    # ── Python ────────────────────────────────────────────────────────────────

    def _analyse_py(self, content: str, rel: Path):
        name = str(rel)

        # Frameworks
        if "django" in content.lower():
            self.frameworks.add("Django")
        if "flask" in content.lower():
            self.frameworks.add("Flask")
        if "fastapi" in content.lower():
            self.frameworks.add("FastAPI")
        if "sqlalchemy" in content.lower():
            self.frameworks.add("SQLAlchemy")
        if "celery" in content.lower():
            self.frameworks.add("Celery")
        if "openai" in content.lower():
            self.frameworks.add("OpenAI")
            self.ai_integrations.append({"type": "OpenAI", "file": name})
        if "langchain" in content.lower():
            self.frameworks.add("LangChain")
            self.ai_integrations.append({"type": "LangChain", "file": name})
        if "anthropic" in content.lower():
            self.frameworks.add("Anthropic Claude")
            self.ai_integrations.append({"type": "Anthropic Claude", "file": name})
        if "tesseract" in content.lower() or "pytesseract" in content.lower():
            self.ai_integrations.append({"type": "OCR/Tesseract", "file": name})
        if "stripe" in content.lower():
            self.third_party.append({"service": "Stripe", "file": name})
        if "firebase" in content.lower():
            self.third_party.append({"service": "Firebase", "file": name})
        if "twilio" in content.lower():
            self.third_party.append({"service": "Twilio", "file": name})

        # FastAPI / Flask routes
        for m in re.finditer(r'@(?:app|router)\.(get|post|put|patch|delete)\s*\(\s*[\'"]([^\'"]+)[\'"]', content):
            self.routes.append({"method": m.group(1).upper(), "path": m.group(2), "file": name})

        # Classes and functions (AST)
        try:
            tree = ast.parse(content)
            for node in ast.walk(tree):
                if isinstance(node, ast.ClassDef):
                    cname = node.name
                    entry = {"name": cname, "file": name}
                    low = cname.lower()
                    if "model" in low or "schema" in low:
                        self.db_models.append(entry)
                    elif "service" in low:
                        self.services.append(entry)
                    elif "controller" in low or "view" in low:
                        self.controllers.append(entry)
                    elif "middleware" in low:
                        self.middleware.append(entry)
                    else:
                        self.components.append(entry)
                elif isinstance(node, ast.FunctionDef):
                    fname = node.name
                    low = fname.lower()
                    if "auth" in low or "login" in low or "token" in low:
                        self.auth_patterns.append({"type": "function", "name": fname, "file": name})
        except SyntaxError:
            pass

    # ── Dart / Flutter ────────────────────────────────────────────────────────

    def _analyse_dart(self, content: str, rel: Path):
        name = str(rel)
        self.frameworks.add("Flutter/Dart")

        if "StatefulWidget" in content or "StatelessWidget" in content:
            for m in re.finditer(r'class\s+(\w+)\s+extends\s+(?:Stateful|Stateless)Widget', content):
                self.components.append({"name": m.group(1), "file": name})
        if "Provider" in content or "ChangeNotifier" in content:
            self.frameworks.add("Provider (Flutter)")
            self.context_providers.append({"name": "Provider", "file": name})
        if "Bloc" in content or "Cubit" in content:
            self.frameworks.add("Flutter BLoC")
        if "GetX" in content:
            self.frameworks.add("GetX")
        if "Riverpod" in content:
            self.frameworks.add("Riverpod")
        if "dio" in content.lower():
            self.frameworks.add("Dio (HTTP)")

        for m in re.finditer(r'class\s+(\w+)', content):
            cname = m.group(1)
            low = cname.lower()
            if "model" in low:
                self.db_models.append({"name": cname, "file": name})
            elif "service" in low:
                self.services.append({"name": cname, "file": name})
            elif "controller" in low:
                self.controllers.append({"name": cname, "file": name})
            elif "repo" in low or "repository" in low:
                self.services.append({"name": cname, "file": name})

    # ── YAML ──────────────────────────────────────────────────────────────────

    def _analyse_yaml(self, content: str, rel: Path):
        name = str(rel)
        low = content.lower()

        if "docker" in name.lower():
            self.docker_info[name] = "Dockerfile/docker-compose"
        if "github/workflows" in name or ".github" in name:
            self.ci_cd.append({"type": "GitHub Actions", "file": name})
        if "gitlab-ci" in name:
            self.ci_cd.append({"type": "GitLab CI", "file": name})
        if "pubspec" in name:
            self.frameworks.add("Flutter/Dart")
            # Dependencies from pubspec.yaml
            for m in re.finditer(r'^(\s{2}[\w_]+):\s*\^?[\d.]+', content, re.MULTILINE):
                dep = m.group(1).strip()
                if dep not in ("flutter", "sdk"):
                    self.dependencies.setdefault("dart", []).append(dep)
        if "kubernetes" in low or "k8s" in low or "helm" in low:
            self.ci_cd.append({"type": "Kubernetes/Helm", "file": name})

    # ── JSON files ────────────────────────────────────────────────────────────

    def _analyse_json_file(self, content: str, rel: Path, fpath: Path):
        name = str(rel)
        fname = fpath.name

        if fname == "package.json":
            try:
                data = json.loads(content)
                deps = {**data.get("dependencies", {}), **data.get("devDependencies", {})}
                self.dependencies[name] = deps
                # Detect frameworks from package.json
                for pkg in deps:
                    if "next" == pkg:
                        self.frameworks.add("Next.js")
                    if "react" == pkg:
                        self.frameworks.add("React")
                    if "express" == pkg:
                        self.frameworks.add("Express.js")
                    if "nestjs" in pkg or "@nestjs/core" == pkg:
                        self.frameworks.add("NestJS")
                    if "prisma" in pkg:
                        self.frameworks.add("Prisma ORM")
                    if "mongoose" == pkg:
                        self.frameworks.add("Mongoose/MongoDB")
                    if "socket.io" in pkg:
                        self.frameworks.add("Socket.io / WebSockets")
                    if "firebase" in pkg:
                        self.frameworks.add("Firebase")
                    if "stripe" == pkg:
                        self.frameworks.add("Stripe")
                    if "openai" == pkg:
                        self.frameworks.add("OpenAI")
                    if "@anthropic-ai" in pkg:
                        self.frameworks.add("Anthropic Claude")
                    if "langchain" in pkg:
                        self.frameworks.add("LangChain")
                    if "tailwindcss" == pkg:
                        self.frameworks.add("Tailwind CSS")
                    if "redux" in pkg:
                        self.frameworks.add("Redux")
                    if "zustand" == pkg:
                        self.frameworks.add("Zustand")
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
                self.env_vars.append({"key": key, "file": name})
                # Warn if actual value looks like a real secret
                if val and val not in ("", '""', "''", "your_key_here", "changeme", "xxx") and len(val) > 8:
                    if any(kw in key.upper() for kw in ("SECRET", "PASSWORD", "API_KEY", "TOKEN", "PRIVATE")):
                        self.secrets_warnings.append({"type": "potential_secret_in_env", "key": key, "file": name})

    # ── Prisma ────────────────────────────────────────────────────────────────

    def _analyse_prisma(self, content: str, rel: Path):
        name = str(rel)
        self.frameworks.add("Prisma ORM")
        for m in re.finditer(r'model\s+(\w+)\s*\{', content):
            self.db_models.append({"name": m.group(1), "file": name, "type": "Prisma Model"})
        for m in re.finditer(r'enum\s+(\w+)\s*\{', content):
            self.schemas.append({"name": m.group(1), "file": name, "type": "Prisma Enum"})
        if "datasource" in content.lower():
            if "postgresql" in content.lower():
                self.frameworks.add("PostgreSQL")
            if "mysql" in content.lower():
                self.frameworks.add("MySQL")
            if "sqlite" in content.lower():
                self.frameworks.add("SQLite")
            if "mongodb" in content.lower():
                self.frameworks.add("MongoDB")

    # ── SQL ───────────────────────────────────────────────────────────────────

    def _analyse_sql(self, content: str, rel: Path):
        name = str(rel)
        self.frameworks.add("SQL Database")
        for m in re.finditer(r'CREATE\s+TABLE\s+(?:IF\s+NOT\s+EXISTS\s+)?["`]?(\w+)["`]?', content, re.IGNORECASE):
            self.db_models.append({"name": m.group(1), "file": name, "type": "SQL Table"})
        if "migration" in name.lower() or "migrate" in name.lower():
            self.migrations.append({"file": name})

    # ── Markdown ──────────────────────────────────────────────────────────────

    def _analyse_markdown(self, content: str, rel: Path):
        pass  # README etc. captured in project_summary

    # ── Secrets & TODOs ───────────────────────────────────────────────────────

    _SECRET_PATTERNS = [
        (r'(?i)(api[_-]?key|apikey)\s*[=:]\s*["\']([A-Za-z0-9_\-]{20,})["\']', "API Key"),
        (r'(?i)(secret|password|passwd|pwd)\s*[=:]\s*["\']([^"\']{8,})["\']', "Password/Secret"),
        (r'(?i)(token|auth[_-]?token)\s*[=:]\s*["\']([A-Za-z0-9._\-]{20,})["\']', "Token"),
        (r'(?i)(private[_-]?key)\s*[=:]\s*["\']([^"\']{10,})["\']', "Private Key"),
        (r'sk-[A-Za-z0-9]{20,}', "OpenAI Key"),
        (r'AKIA[0-9A-Z]{16}', "AWS Access Key"),
        (r'(?i)ghp_[A-Za-z0-9]{36}', "GitHub Token"),
    ]

    def _check_secrets(self, content: str, rel: Path):
        # Skip .env.example files
        if "example" in str(rel).lower():
            return
        for pat, label in self._SECRET_PATTERNS:
            for m in re.finditer(pat, content):
                self.secrets_warnings.append({
                    "type": label,
                    "file": str(rel),
                    "match_preview": m.group(0)[:40] + "…",
                })

    def _check_todos(self, content: str, rel: Path):
        for i, line in enumerate(content.splitlines(), 1):
            if re.search(r'\b(TODO|FIXME|HACK|BUG|XXX)\b', line):
                self.todos.append({
                    "file": str(rel),
                    "line": i,
                    "text": line.strip()[:120],
                })

    # ── Tree ──────────────────────────────────────────────────────────────────

    def build_tree(self) -> str:
        lines = [str(self.root.name) + "/"]
        seen_dirs: set = set()

        def _walk(path: Path, prefix: str, depth: int):
            if depth > 8:
                return
            try:
                items = sorted(path.iterdir(), key=lambda p: (p.is_file(), p.name.lower()))
            except PermissionError:
                return
            dirs = [p for p in items if p.is_dir() and p.name not in IGNORE_DIRS]
            files = [p for p in items if p.is_file() and p.suffix not in IGNORE_EXTENSIONS]
            entries = dirs + files[:30]  # cap files per dir to keep tree readable
            for idx, entry in enumerate(entries):
                connector = "└── " if idx == len(entries) - 1 else "├── "
                lines.append(prefix + connector + entry.name + ("/" if entry.is_dir() else ""))
                if entry.is_dir() and str(entry) not in seen_dirs:
                    seen_dirs.add(str(entry))
                    extension = "    " if idx == len(entries) - 1 else "│   "
                    _walk(entry, prefix + extension, depth + 1)
            if len(files) > 30:
                lines.append(prefix + f"    … and {len(files)-30} more files")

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

        # Duplicates
        duplicates = [paths for paths in self.file_hashes.values() if len(paths) > 1]

        # File size leaders
        sized = []
        for f in self.all_files:
            try:
                sized.append((f.stat().st_size, str(f.relative_to(self.root))))
            except Exception:
                pass
        largest = sorted(sized, reverse=True)[:20]

        ext_counts = Counter(f.suffix.lower() for f in self.all_files if f.suffix)

        # 1. project_tree.txt
        tree = self.build_tree()
        (self.output_dir / "project_tree.txt").write_text(tree, encoding="utf-8")

        # 2. statistics.json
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

        # 3. project_summary.json
        summary = {
            "project_name": self.root.name,
            "analysed_at": datetime.now().isoformat(),
            "root_path": str(self.root),
            "frameworks_detected": sorted(self.frameworks),
            "total_files": self.stats["total_files"],
            "total_size_mb": round(self.stats["total_bytes"] / 1e6, 2),
            "lines_of_code": self.line_stats["code"],
        }
        self._write_json("project_summary.json", summary)

        # 4. dependencies.json
        self._write_json("dependencies.json", self.dependencies)

        # 5. routes.json
        routes_deduped = list({(r["method"], r["path"]): r for r in self.routes}.values())
        self._write_json("routes.json", routes_deduped)

        # 6. api_endpoints.json
        eps_deduped = list({e["endpoint"]: e for e in self.api_endpoints}.values())
        self._write_json("api_endpoints.json", eps_deduped)

        # 7. database_models.json
        self._write_json("database_models.json", {
            "models": self._dedupe(self.db_models),
            "schemas": self._dedupe(self.schemas),
            "migrations": self.migrations,
        })

        # 8. frontend_components.json
        self._write_json("frontend_components.json", {
            "pages": self._dedupe(self.pages, "file"),
            "components": self._dedupe(self.components)[:200],
            "context_providers": self._dedupe(self.context_providers),
            "hooks": self._dedupe(self.hooks),
        })

        # 9. backend_services.json
        self._write_json("backend_services.json", {
            "services": self._dedupe(self.services),
            "controllers": self._dedupe(self.controllers),
            "middleware": self._dedupe(self.middleware),
        })

        # 10. authentication.json
        self._write_json("authentication.json", {
            "patterns": self._dedupe(self.auth_patterns, "type"),
            "env_vars_related": [e for e in self.env_vars if any(kw in e["key"].upper() for kw in ("AUTH", "JWT", "SECRET", "PASSWORD", "TOKEN", "OAUTH"))],
        })

        # 11. ai_integrations.json (merged into architecture)
        self._write_json("ai_integrations.json", {
            "integrations": self._dedupe(self.ai_integrations, "type"),
            "third_party": self._dedupe(self.third_party, "service"),
        })

        # 12. architecture.md
        self._write_architecture(tree, stats_data, routes_deduped)

        # 13. risks.md
        self._write_risks(duplicates)

        # 14. requirements.md
        self._write_requirements()

        # 15. llm_context.md  ← the golden file
        self._write_llm_context(tree, stats_data, routes_deduped, eps_deduped)

        print(f"\n  ✅ Analysis complete → {self.output_dir}/")

    # ── Writers ───────────────────────────────────────────────────────────────

    def _write_json(self, fname: str, data):
        path = self.output_dir / fname
        path.write_text(json.dumps(data, indent=2, default=str), encoding="utf-8")

    def _write_architecture(self, tree: str, stats: dict, routes: list):
        lines = [
            f"# Architecture Overview — {self.root.name}",
            f"\n_Generated: {datetime.now().strftime('%Y-%m-%d %H:%M')}_\n",
            "## Detected Frameworks & Technologies\n",
        ]
        for fw in sorted(self.frameworks):
            lines.append(f"- {fw}")
        lines += [
            "\n## Project Statistics\n",
            f"| Metric | Value |",
            f"|--------|-------|",
            f"| Total Files | {stats['total_files']:,} |",
            f"| Total Size | {stats['total_size_mb']} MB |",
            f"| Lines of Code | {stats['lines']['code']:,} |",
            f"| Comment % | {stats['comment_percentage']}% |",
            f"| TODO/FIXME | {len(self.todos)} |",
            "\n## Languages\n",
        ]
        for lang, cnt in sorted(stats["languages"].items(), key=lambda x: -x[1]):
            lines.append(f"- **{lang}**: {cnt} files")

        lines += ["\n## API Routes\n"]
        if routes:
            lines.append("| Method | Path | File |")
            lines.append("|--------|------|------|")
            for r in routes[:60]:
                lines.append(f"| `{r['method']}` | `{r['path']}` | {r.get('file','?')} |")
            if len(routes) > 60:
                lines.append(f"\n_… and {len(routes)-60} more routes_")
        else:
            lines.append("_No routes detected via static analysis._")

        lines += ["\n## Database Models\n"]
        for m in self.db_models[:40]:
            lines.append(f"- **{m['name']}** ({m.get('type','Model')}) — `{m.get('file','?')}`")

        lines += ["\n## Auth Patterns\n"]
        for a in self._dedupe(self.auth_patterns, "type"):
            lines.append(f"- {a['type']} — `{a.get('file','?')}`")

        lines += ["\n## AI Integrations\n"]
        for ai in self._dedupe(self.ai_integrations, "type"):
            lines.append(f"- {ai['type']} — `{ai.get('file','?')}`")

        lines += ["\n## Third-Party Services\n"]
        for tp in self._dedupe(self.third_party, "service"):
            lines.append(f"- {tp['service']} — `{tp.get('file','?')}`")

        (self.output_dir / "architecture.md").write_text("\n".join(lines), encoding="utf-8")

    def _write_risks(self, duplicates: list):
        lines = [
            f"# Risk Report — {self.root.name}",
            f"\n_Generated: {datetime.now().strftime('%Y-%m-%d %H:%M')}_\n",
            "## ⚠️ Security Warnings\n",
        ]
        if self.secrets_warnings:
            for w in self.secrets_warnings[:50]:
                lines.append(f"- **{w['type']}** in `{w['file']}`" + (f": `{w.get('match_preview','')}`" if w.get("match_preview") else ""))
        else:
            lines.append("_No obvious hardcoded secrets detected._")

        lines += ["\n## 📋 TODO / FIXME Comments\n"]
        for t in self.todos[:50]:
            lines.append(f"- `{t['file']}:{t['line']}` — {t['text']}")
        if len(self.todos) > 50:
            lines.append(f"\n_… and {len(self.todos)-50} more_")

        lines += ["\n## 🔁 Duplicate Files\n"]
        if duplicates:
            for group in duplicates[:20]:
                lines.append("- " + " | ".join(group))
        else:
            lines.append("_No exact duplicate files detected._")

        (self.output_dir / "risks.md").write_text("\n".join(lines), encoding="utf-8")

    def _write_requirements(self):
        lines = [
            f"# Inferred Requirements — {self.root.name}",
            f"\n_Generated: {datetime.now().strftime('%Y-%m-%d %H:%M')}_\n",
            "## Functional Requirements (inferred from code)\n",
        ]

        # Auth
        if self.auth_patterns:
            lines.append("### Authentication & Security")
            for a in self._dedupe(self.auth_patterns, "type"):
                lines.append(f"- The system implements **{a['type']}**")

        # DB
        if self.db_models:
            lines.append("\n### Data Management")
            lines.append(f"- The system manages **{len(self.db_models)} database models/tables**")
            for m in self.db_models[:15]:
                lines.append(f"  - `{m['name']}`")

        # Routes
        if self.routes:
            lines.append("\n### API Capabilities")
            methods = Counter(r["method"] for r in self.routes)
            for method, cnt in methods.most_common():
                lines.append(f"- {cnt} **{method}** endpoint(s)")

        # AI
        if self.ai_integrations:
            lines.append("\n### AI / ML Capabilities")
            for ai in self._dedupe(self.ai_integrations, "type"):
                lines.append(f"- Integration with **{ai['type']}**")

        # Third party
        if self.third_party:
            lines.append("\n### Third-Party Integrations")
            for tp in self._dedupe(self.third_party, "service"):
                lines.append(f"- **{tp['service']}**")

        # Frontend
        if self.pages:
            lines.append(f"\n### Frontend")
            lines.append(f"- **{len(self.pages)} pages/screens** detected")
            lines.append(f"- **{len(self.components)} components** detected")

        (self.output_dir / "requirements.md").write_text("\n".join(lines), encoding="utf-8")

    def _write_llm_context(self, tree: str, stats: dict, routes: list, endpoints: list):
        """The golden file — structured context for feeding into an LLM."""
        lines = [
            f"# LLM Context File — {self.root.name}",
            "",
            "> This file was auto-generated by the Project Analyzer.",
            "> Paste it into ChatGPT, Claude, or another AI to give instant full project context.",
            "",
            "---",
            "",
            "## 1. Project Identity",
            "",
            f"- **Project Name**: {self.root.name}",
            f"- **Analysed**: {datetime.now().strftime('%Y-%m-%d %H:%M')}",
            f"- **Root Path**: `{self.root}`",
            "",
            "## 2. Technology Stack",
            "",
            "### Frameworks & Libraries",
        ]
        for fw in sorted(self.frameworks):
            lines.append(f"- {fw}")

        lines += [
            "",
            "### Languages Used",
        ]
        for lang, cnt in sorted(stats["languages"].items(), key=lambda x: -x[1])[:12]:
            lines.append(f"- {lang}: {cnt} files")

        lines += [
            "",
            "## 3. Project Scale",
            "",
            f"| Metric | Value |",
            f"|--------|-------|",
            f"| Files | {stats['total_files']:,} |",
            f"| Size | {stats['total_size_mb']} MB |",
            f"| Lines of Code | {stats['lines']['code']:,} |",
            f"| Lines (total) | {stats['lines']['total']:,} |",
            f"| Comment % | {stats['comment_percentage']}% |",
            f"| Binary Files | {stats['binary_files']} |",
            "",
            "## 4. Project Structure (Directory Tree)",
            "",
            "```",
            tree[:8000],  # cap to keep context manageable
        ]
        if len(tree) > 8000:
            lines.append("… (tree truncated, see project_tree.txt for full version)")
        lines.append("```")

        lines += [
            "",
            "## 5. Database Layer",
            "",
            "### Models / Tables",
        ]
        for m in self.db_models[:50]:
            lines.append(f"- `{m['name']}` ({m.get('type', 'Model')}) — `{m.get('file', '?')}`")

        lines += [
            "",
            "### Schemas / Enums",
        ]
        for s in self.schemas[:30]:
            lines.append(f"- `{s['name']}` ({s.get('type', 'Schema')}) — `{s.get('file', '?')}`")

        lines += [
            "",
            f"Migrations detected: {len(self.migrations)}",
            "",
            "## 6. API & Routes",
            "",
            "### Backend Routes (static analysis)",
        ]
        if routes:
            lines.append("| Method | Path | File |")
            lines.append("|--------|------|------|")
            for r in routes[:80]:
                lines.append(f"| `{r['method']}` | `{r['path']}` | `{r.get('file','?')}` |")
            if len(routes) > 80:
                lines.append(f"\n_… {len(routes)-80} more routes — see routes.json_")
        else:
            lines.append("_None detected via static analysis._")

        lines += [
            "",
            "### API Endpoint Calls (client-side)",
        ]
        for ep in endpoints[:30]:
            lines.append(f"- `{ep['endpoint']}` — {ep.get('file','?')}")

        lines += [
            "",
            "## 7. Frontend",
            "",
            f"- **Pages / Screens**: {len(self.pages)}",
            f"- **Components**: {len(self.components)}",
            f"- **Context Providers**: {len(self.context_providers)}",
            f"- **Custom Hooks**: {len(self.hooks)}",
            "",
            "### Pages",
        ]
        for p in self.pages[:40]:
            lines.append(f"- `{p.get('file', p.get('path', '?'))}`")

        lines += [
            "",
            "### Notable Components",
        ]
        for c in self.components[:30]:
            lines.append(f"- `{c['name']}` — `{c.get('file','?')}`")

        lines += [
            "",
            "## 8. Backend Services & Controllers",
            "",
            "### Services",
        ]
        for s in self.services[:30]:
            lines.append(f"- `{s['name']}` — `{s.get('file','?')}`")

        lines += [
            "",
            "### Controllers",
        ]
        for c in self.controllers[:30]:
            lines.append(f"- `{c['name']}` — `{c.get('file','?')}`")

        lines += [
            "",
            "### Middleware",
        ]
        for m in self.middleware[:20]:
            lines.append(f"- `{m['name']}` — `{m.get('file','?')}`")

        lines += [
            "",
            "## 9. Authentication & Security",
            "",
        ]
        for a in self._dedupe(self.auth_patterns, "type"):
            lines.append(f"- **{a['type']}** (`{a.get('file','?')}`)")

        lines += [
            "",
            "### Environment Variables (keys only)",
        ]
        for e in self.env_vars[:60]:
            lines.append(f"- `{e['key']}`")

        lines += [
            "",
            "## 10. AI / ML Integrations",
            "",
        ]
        if self.ai_integrations:
            for ai in self._dedupe(self.ai_integrations, "type"):
                lines.append(f"- **{ai['type']}** — `{ai.get('file','?')}`")
        else:
            lines.append("_None detected._")

        lines += [
            "",
            "## 11. Third-Party Services",
            "",
        ]
        if self.third_party:
            for tp in self._dedupe(self.third_party, "service"):
                lines.append(f"- **{tp['service']}** — `{tp.get('file','?')}`")
        else:
            lines.append("_None detected._")

        lines += [
            "",
            "## 12. CI/CD & Infrastructure",
            "",
        ]
        for ci in self.ci_cd:
            lines.append(f"- **{ci['type']}** — `{ci.get('file','?')}`")
        if self.docker_info:
            for f in self.docker_info:
                lines.append(f"- Docker config: `{f}`")
        if not self.ci_cd and not self.docker_info:
            lines.append("_No CI/CD or Docker config detected._")

        lines += [
            "",
            "## 13. Risks & Code Quality",
            "",
            f"- **Security warnings**: {len(self.secrets_warnings)}",
            f"- **TODO/FIXME comments**: {len(self.todos)}",
            f"- **Duplicate file groups**: {sum(1 for v in self.file_hashes.values() if len(v) > 1)}",
            "",
            "---",
            "",
            "## Suggested Prompts to Use With This File",
            "",
            "1. **SRS**: _\"Based on this project analysis, generate a complete Software Requirements Specification (SRS) document.\"_",
            "2. **Architecture diagram**: _\"Generate a PlantUML or Mermaid architecture diagram for this project.\"_",
            "3. **API docs**: _\"Generate OpenAPI 3.0 documentation for all the routes listed above.\"_",
            "4. **ERD**: _\"Generate an Entity-Relationship Diagram based on the database models.\"_",
            "5. **Security review**: _\"Identify security vulnerabilities based on this codebase analysis.\"_",
            "6. **Refactoring**: _\"Suggest refactoring opportunities based on the project structure.\"_",
            "7. **Deployment docs**: _\"Generate deployment documentation for this project.\"_",
        ]

        (self.output_dir / "llm_context.md").write_text("\n".join(lines), encoding="utf-8")

    # ── Main entry ─────────────────────────────────────────────────────────────

    def run(self):
        t0 = time.time()
        print(f"\n{'='*60}")
        print(f"  Project Analyzer")
        print(f"{'='*60}")
        print(f"  Target : {self.root}")
        print(f"  Output : {self.output_dir}")
        print(f"{'='*60}\n")

        print("[ 1/3 ] Walking directory tree…")
        self.walk()

        print("\n[ 2/3 ] Analysing files…")
        self.analyse_files()

        print("\n[ 3/3 ] Generating reports…")
        self.generate_outputs()

        elapsed = time.time() - t0
        print(f"\n{'='*60}")
        print(f"  Done in {elapsed:.1f}s")
        print(f"{'='*60}")
        print(f"\n  Output files:")
        for f in sorted((self.output_dir).iterdir()):
            size = f.stat().st_size
            print(f"    {f.name:<35} {size/1024:>7.1f} KB")
        print(f"\n  ⭐  Start with: {self.output_dir}/llm_context.md")
        print()


# ─── CLI ─────────────────────────────────────────────────────────────────────

def main():
    parser = argparse.ArgumentParser(
        description="Analyze a software project and generate comprehensive documentation.",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  python analyze_project.py .
  python analyze_project.py /path/to/MediVital
  python analyze_project.py /path/to/MediVital --output my_analysis
        """
    )
    parser.add_argument(
        "project_path",
        nargs="?",
        default=".",
        help="Path to the project root (default: current directory)",
    )
    parser.add_argument(
        "--output", "-o",
        default="analysis",
        help="Output directory name (default: analysis)",
    )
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
