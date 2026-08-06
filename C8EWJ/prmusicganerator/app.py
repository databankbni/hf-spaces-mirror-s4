"""BM3Auto-KCC as a Hugging Face Space: browse + arrange + generate a
BeatMaker3 setlist, using only the JSON index + template .bm3 files pushed
here by the Mac-side tool/push_to_hf.py — no audio file ever reaches this
process. Generation uses bm3.setlist_build.build_arrangement's clip_metadata
parameter so frames/rate come from the index instead of a real wav header.

The resulting .bm3 (path-references + numbers only, no audio bytes) is
returned to the browser as base64 inside the JSON response; the user
downloads it and drops it into their local Sessions/<out_name>/ folder next
to the real audio, then syncs to iPad as usual.
"""
from __future__ import annotations

import base64
import json
import os
import sys
import tempfile
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import urlparse, parse_qs

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from bm3.model import Document
from bm3.pathsafe import UnsafePathError, safe_child_name
from bm3.setlist_build import build_arrangement, clip_metadata_from_index, read_arrangement

HERE = os.path.dirname(os.path.abspath(__file__))
DATA_DIR = os.path.join(HERE, "data")
INDEX_PATH = os.path.join(DATA_DIR, "bm3_index.json")
TEMPLATES_DIR = os.path.join(DATA_DIR, "templates")
PORT = int(os.environ.get("PORT", 7860))
DEBUG = os.environ.get("BM3_DEBUG", "").strip() == "1"


def load_index():
    try:
        with open(INDEX_PATH, encoding="utf-8") as f:
            return json.load(f)
    except OSError:
        return None


def template_path(project: str) -> str:
    safe_child_name(project)  # single component, no traversal
    return os.path.join(TEMPLATES_DIR, f"{project}.bm3")


class Handler(BaseHTTPRequestHandler):
    def log_message(self, *a):
        pass

    def _json(self, obj, code=200):
        body = json.dumps(obj, ensure_ascii=False).encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def _error_body(self, e):
        if DEBUG:
            import traceback
            return {"error": str(e), "trace": traceback.format_exc()}
        return {"error": str(e)}

    def do_GET(self):
        u = urlparse(self.path)
        q = parse_qs(u.query)
        try:
            if u.path == "/":
                self._html()
            elif u.path == "/api/index":
                idx = load_index()
                self._json(idx if idx is not None else {"error": "no index yet", "projects": [], "folders": []})
            elif u.path == "/api/arrangement":
                self._json({"arrangement": self._read_arrangement(q["project"][0])})
            else:
                self._json({"error": "not found"}, 404)
        except UnsafePathError as e:
            self._json({"error": str(e)}, 400)
        except Exception as e:
            self._json(self._error_body(e), 500)

    def do_POST(self):
        u = urlparse(self.path)
        length = int(self.headers.get("Content-Length", 0))
        data = json.loads(self.rfile.read(length) or b"{}")
        try:
            if u.path == "/api/generate":
                self._json(self._generate(data))
            elif u.path == "/api/arrangement_upload":
                self._json(self._arrangement_upload(data))
            else:
                self._json({"error": "not found"}, 404)
        except UnsafePathError as e:
            self._json({"error": str(e)}, 400)
        except Exception as e:
            self._json(self._error_body(e), 500)

    def _require_project(self, project, idx):
        names = {p["name"] for p in idx.get("projects", [])} if idx else set()
        if project not in names:
            raise UnsafePathError(f"unknown project: {project!r}")

    def _read_arrangement(self, project):
        idx = load_index()
        if idx is None:
            raise RuntimeError("no index published yet")
        self._require_project(project, idx)
        doc = Document.load(template_path(project))
        return read_arrangement(doc)

    def _arrangement_upload(self, data):
        """Arrangement of a .bm3 the user uploaded from the browser, instead
        of one of the published templates — e.g. a newer/local version they
        haven't pushed via push_to_hf.py yet."""
        b64 = data.get("bm3_base64")
        if not b64:
            return {"error": "bm3_base64 がありません"}
        try:
            raw = base64.b64decode(b64)
            doc = Document.parse(raw)
        except Exception:
            return {"error": ".bm3 として読み込めませんでした（壊れているか対応外の形式です）"}
        return {"arrangement": read_arrangement(doc)}

    def _generate(self, data):
        idx = load_index()
        if idx is None:
            return {"error": "インデックスが公開されていません。Mac側でHF公開更新.commandを実行してください。"}
        uploaded_b64 = data.get("uploaded_bm3_base64")
        out_name = data["out_name"].strip()
        if not out_name:
            return {"error": "出力セッション名を入力してください"}
        safe_child_name(out_name)

        if uploaded_b64:
            try:
                doc = Document.parse(base64.b64decode(uploaded_b64))
            except Exception:
                return {"error": ".bm3 として読み込めませんでした（壊れているか対応外の形式です）"}
        else:
            project = data["project"]
            self._require_project(project, idx)
            if out_name == project:
                return {"error": "出力名は元プロジェクトと別にしてください"}
            doc = Document.load(template_path(project))

        clip_metadata = clip_metadata_from_index(idx)
        spec = {
            "out_name": out_name,
            "insert_blanks": data.get("insert_blanks", True),
            "preserve_substr": data.get("preserve_substr", []),
            "items": data["items"],
        }
        with tempfile.TemporaryDirectory() as virtual_sessions:
            result = build_arrangement(doc, virtual_sessions, spec, clip_metadata=clip_metadata)
            with open(result["path"], "rb") as f:
                raw = f.read()
        result["bm3_base64"] = base64.b64encode(raw).decode("ascii")
        result["filename"] = f"{out_name}.bm3"
        result["path"] = f"{out_name}/{out_name}.bm3"  # Sessions-relative, not a server path
        return result

    def _html(self):
        with open(os.path.join(HERE, "gui_remote.html"), "rb") as f:
            body = f.read()
        self.send_response(200)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)


def main():
    httpd = ThreadingHTTPServer(("0.0.0.0", PORT), Handler)
    print(f"BM3Auto-KCC (HF Space) listening on 0.0.0.0:{PORT}")
    httpd.serve_forever()


if __name__ == "__main__":
    main()
