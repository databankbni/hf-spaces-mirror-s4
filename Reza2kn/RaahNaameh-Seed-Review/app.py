"""Proxy private seed assets through the same authenticated origin as Argilla."""

import os
import json
import glob
import shutil
import sqlite3
import subprocess
import time
from urllib.parse import quote

import requests
from huggingface_hub import HfApi, hf_hub_download
from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import Response, StreamingResponse
from pydantic import BaseModel
from argilla_server import app as argilla_app
from starlette.background import BackgroundTask


app = FastAPI()

ASSET_REPO = os.environ.get("SEED_ASSET_REPO", "Reza2kn/raahnaameh-seed69k-assets")
EDIT_PREFIX = os.environ.get("SEED_LAYOUT_EDIT_PREFIX", "layout-edits")
ADMIN_LOG_PATH = "/tmp/raahnaameh_reindex.log"
ADMIN_PID_PATH = "/tmp/raahnaameh_reindex.pid"


class LayoutEditPayload(BaseModel):
    page_id: str
    boxes: list[dict]
    source: str | None = None

GLOBAL_STYLE = """
<style id="raahnaameh-vazirmatn-global">
@font-face {
  font-family: "Vazirmatn";
  src: url("/seed-ui/font/Regular.woff2") format("woff2");
  font-weight: 400; font-style: normal; font-display: swap;
}
@font-face {
  font-family: "Vazirmatn";
  src: url("/seed-ui/font/SemiBold.woff2") format("woff2");
  font-weight: 600 900; font-style: normal; font-display: swap;
}
html, body, button, input, textarea, select, option, label, legend,
[role="button"], [contenteditable="true"], .prose, .ProseMirror {
  font-family: "Vazirmatn", Tahoma, sans-serif !important;
}
html, body { font-size: 20px !important; }
button, input, textarea, select, option, [contenteditable="true"] {
  font-size: 20px !important; line-height: 1.8 !important;
}
label, legend, p, li, [dir="rtl"], :lang(fa), .prose, .ProseMirror {
  font-size: 20px !important; line-height: 1.95 !important;
}
h1 { font-size: 30px !important; }
h2 { font-size: 26px !important; }
h3 { font-size: 23px !important; }
</style>
"""


@app.middleware("http")
async def inject_global_font(request: Request, call_next):
    request.scope["headers"] = [
        (key, value) for key, value in request.scope.get("headers", [])
        if key.lower() != b"accept-encoding"
    ]
    response = await call_next(request)
    if "text/html" not in response.headers.get("content-type", ""):
        return response
    chunks = []
    async for chunk in response.body_iterator:
        chunks.append(chunk.encode("utf-8") if isinstance(chunk, str) else bytes(chunk))
    body = b"".join(chunks)
    html = body.decode("utf-8", errors="replace")
    if "raahnaameh-vazirmatn-global" not in html:
        html = html.replace("</head>", GLOBAL_STYLE + "</head>")
    headers = {key: value for key, value in response.headers.items() if key.lower() not in {"content-length", "content-encoding"}}
    return Response(html.encode("utf-8"), status_code=response.status_code, headers=headers, media_type="text/html")


@app.get("/seed-ui/font/{weight}.woff2")
def vazirmatn_font(weight: str) -> StreamingResponse:
    if weight not in {"Regular", "SemiBold"}:
        raise HTTPException(status_code=404, detail="Unknown font weight")
    response = requests.get(
        f"https://cdn.jsdelivr.net/gh/rastikerdar/vazirmatn@v33.003/fonts/webfonts/Vazirmatn-{weight}.woff2",
        stream=True,
        timeout=60,
    )
    if response.status_code != 200:
        response.close()
        raise HTTPException(status_code=502, detail="Font unavailable")
    return StreamingResponse(
        response.iter_content(chunk_size=128 * 1024),
        media_type="font/woff2",
        headers={"Cache-Control": "public, max-age=31536000, immutable"},
        background=BackgroundTask(response.close),
    )


@app.get("/seed-assets/{asset_path:path}")
def seed_asset(asset_path: str) -> StreamingResponse:
    if not asset_path or ".." in asset_path.split("/"):
        raise HTTPException(status_code=400, detail="Invalid asset path")
    encoded = "/".join(quote(part) for part in asset_path.split("/"))
    response = requests.get(
        f"https://huggingface.co/datasets/{ASSET_REPO}/resolve/main/{encoded}",
        headers={"Authorization": f"Bearer {os.environ['HF_TOKEN']}"},
        stream=True,
        timeout=60,
    )
    if response.status_code != 200:
        response.close()
        raise HTTPException(status_code=response.status_code, detail="Asset unavailable")
    return StreamingResponse(
        response.iter_content(chunk_size=256 * 1024),
        media_type=response.headers.get("content-type", "image/jpeg"),
        headers={"Cache-Control": "private, max-age=3600"},
        background=BackgroundTask(response.close),
    )


def _validate_page_id(page_id: str) -> str:
    if not page_id or "/" in page_id or "\\" in page_id or ".." in page_id:
        raise HTTPException(status_code=400, detail="Invalid page_id")
    return page_id


@app.get("/seed-layout-edits/{page_id}")
def get_seed_layout_edits(page_id: str) -> Response:
    page_id = _validate_page_id(page_id)
    token = os.environ["HF_TOKEN"]
    repo_file = f"{EDIT_PREFIX}/{page_id}.json"
    try:
        local = hf_hub_download(repo_id=ASSET_REPO, repo_type="dataset", filename=repo_file, token=token)
        data = json.loads(open(local, "r", encoding="utf-8").read())
    except Exception:
        data = {"page_id": page_id, "boxes": [], "exists": False}
    return Response(json.dumps(data, ensure_ascii=False), media_type="application/json")


@app.post("/seed-layout-edits/{page_id}")
def save_seed_layout_edits(page_id: str, payload: LayoutEditPayload) -> Response:
    page_id = _validate_page_id(page_id)
    if payload.page_id != page_id:
        raise HTTPException(status_code=400, detail="page_id mismatch")
    token = os.environ["HF_TOKEN"]
    clean_boxes = []
    for idx, box in enumerate(payload.boxes[:200]):
        clean_boxes.append({
            "id": str(box.get("id") or f"e{idx:04d}"),
            "label": str(box.get("label") or "Text"),
            "left_pct": float(box.get("left_pct") or 0),
            "top_pct": float(box.get("top_pct") or 0),
            "width_pct": float(box.get("width_pct") or 0),
            "height_pct": float(box.get("height_pct") or 0),
            "content_text": str(box.get("content_text") or ""),
            "content_html": str(box.get("content_html") or ""),
            "deleted": bool(box.get("deleted") or False),
            "source": str(box.get("source") or "human_edit"),
        })
    data = {
        "page_id": page_id,
        "boxes": clean_boxes,
        "source": payload.source or "argilla_custom_field",
    }
    body = json.dumps(data, ensure_ascii=False, indent=2).encode("utf-8")
    HfApi(token=token).upload_file(
        repo_id=ASSET_REPO,
        repo_type="dataset",
        path_in_repo=f"{EDIT_PREFIX}/{page_id}.json",
        path_or_fileobj=body,
        commit_message=f"Save layout edits for {page_id}",
    )
    return Response(json.dumps({"ok": True, "page_id": page_id, "boxes": len(clean_boxes)}, ensure_ascii=False), media_type="application/json")


def _require_admin(request: Request) -> None:
    auth = request.headers.get("authorization", "")
    token = auth.removeprefix("Bearer ").strip()
    allowed = {
        value
        for value in [
            os.environ.get("SEED_ADMIN_TOKEN"),
            os.environ.get("API_KEY"),
            os.environ.get("HF_TOKEN"),
        ]
        if value
    }
    if not token or token not in allowed:
        raise HTTPException(status_code=403, detail="Forbidden")


def _reindex_status() -> dict:
    pid = None
    running = False
    if os.path.exists(ADMIN_PID_PATH):
        try:
            pid = int(open(ADMIN_PID_PATH, "r", encoding="utf-8").read().strip())
            os.kill(pid, 0)
            running = True
        except ProcessLookupError:
            running = False
        except Exception:
            running = False
    tail = ""
    if os.path.exists(ADMIN_LOG_PATH):
        with open(ADMIN_LOG_PATH, "rb") as handle:
            handle.seek(0, os.SEEK_END)
            size = handle.tell()
            handle.seek(max(0, size - 12000))
            tail = handle.read().decode("utf-8", errors="replace")
    return {"pid": pid, "running": running, "log_tail": tail}


def _find_sqlite_db() -> str:
    roots = [
        os.environ.get("ARGILLA_HOME_PATH", "/data/argilla"),
        "/data",
        "/home/argilla",
    ]
    candidates = []
    for root in roots:
        candidates.extend(glob.glob(os.path.join(root, "**", "*.db"), recursive=True))
        candidates.extend(glob.glob(os.path.join(root, "**", "*.sqlite"), recursive=True))
        candidates.extend(glob.glob(os.path.join(root, "**", "*.sqlite3"), recursive=True))
    candidates = [path for path in dict.fromkeys(candidates) if os.path.isfile(path)]
    if not candidates:
        raise HTTPException(status_code=500, detail="No SQLite database found")
    candidates.sort(key=lambda path: os.path.getsize(path), reverse=True)
    return candidates[0]


SUGGESTIONS_SCHEMA_SQL = """
CREATE TABLE suggestions (
    id CHAR(32) NOT NULL,
    value JSON NOT NULL,
    score JSON,
    agent VARCHAR,
    type VARCHAR(5),
    record_id CHAR(32) NOT NULL,
    question_id CHAR(32) NOT NULL,
    inserted_at DATETIME NOT NULL,
    updated_at DATETIME NOT NULL,
    PRIMARY KEY (id),
    FOREIGN KEY(question_id) REFERENCES questions (id) ON DELETE CASCADE,
    FOREIGN KEY(record_id) REFERENCES records (id) ON DELETE CASCADE,
    CONSTRAINT suggestion_record_id_question_id_uq UNIQUE (record_id, question_id)
);
CREATE INDEX ix_suggestions_question_id ON suggestions (question_id);
CREATE INDEX ix_suggestions_record_id ON suggestions (record_id);
CREATE INDEX ix_suggestions_type ON suggestions (type);
"""


def _drop_and_recreate_suggestions(db_path: str) -> dict:
    statements = [
        "PRAGMA foreign_keys=OFF",
        "DROP INDEX IF EXISTS ix_suggestions_type",
        "DROP INDEX IF EXISTS ix_suggestions_record_id",
        "DROP INDEX IF EXISTS ix_suggestions_question_id",
        "DROP TABLE IF EXISTS suggestions",
        SUGGESTIONS_SCHEMA_SQL,
        "PRAGMA foreign_keys=ON",
    ]
    conn = sqlite3.connect(db_path, timeout=60)
    try:
        conn.execute("BEGIN IMMEDIATE")
        for statement in statements:
            conn.executescript(statement)
        conn.commit()
        integrity = conn.execute("PRAGMA integrity_check").fetchone()[0]
        count = conn.execute("SELECT COUNT(*) FROM suggestions").fetchone()[0]
        return {"method": "drop_recreate", "integrity_check": integrity, "suggestions_count": count}
    finally:
        conn.close()


def _statement_mentions_suggestions(statement: str) -> bool:
    lowered = statement.lower()
    return (
        "suggestions" in lowered
        or "ix_suggestions_" in lowered
        or "suggestion_record_id_question_id_uq" in lowered
    )


def _filter_recover_sql(sql: str) -> str:
    kept = []
    current = []
    for line in sql.splitlines():
        current.append(line)
        if line.rstrip().endswith(";"):
            statement = "\n".join(current)
            if not _statement_mentions_suggestions(statement):
                kept.append(statement)
            current = []
    if current:
        statement = "\n".join(current)
        if not _statement_mentions_suggestions(statement):
            kept.append(statement)
    kept.append(SUGGESTIONS_SCHEMA_SQL)
    return "\n".join(kept) + "\n"


def _recover_without_suggestions(db_path: str, stamp: str) -> dict:
    recovered_sql_path = f"{db_path}.recover.{stamp}.sql"
    filtered_sql_path = f"{db_path}.recover.{stamp}.filtered.sql"
    recovered_db_path = f"{db_path}.recover.{stamp}.db"
    with open(recovered_sql_path, "w", encoding="utf-8") as out:
        proc = subprocess.run(
            ["sqlite3", db_path, ".recover --ignore-freelist"],
            stdout=out,
            stderr=subprocess.PIPE,
            text=True,
            timeout=900,
        )
    if os.path.getsize(recovered_sql_path) == 0:
        raise RuntimeError(f"sqlite3 .recover produced no output: {proc.stderr[-4000:]}")
    recovered_sql = open(recovered_sql_path, "r", encoding="utf-8", errors="replace").read()
    if "CREATE TABLE" not in recovered_sql:
        raise RuntimeError(f"sqlite3 .recover output has no schema. stderr: {proc.stderr[-4000:]}")
    filtered_sql = _filter_recover_sql(recovered_sql)
    with open(filtered_sql_path, "w", encoding="utf-8") as out:
        out.write(filtered_sql)
    if os.path.exists(recovered_db_path):
        os.remove(recovered_db_path)
    with open(filtered_sql_path, "rb") as inp:
        proc = subprocess.run(["sqlite3", recovered_db_path], stdin=inp, stderr=subprocess.PIPE, timeout=900)
    if proc.returncode != 0:
        raise RuntimeError(f"sqlite3 import failed: {proc.stderr.decode('utf-8', errors='replace')[-4000:]}")
    conn = sqlite3.connect(recovered_db_path, timeout=60)
    try:
        integrity = conn.execute("PRAGMA integrity_check").fetchone()[0]
        count = conn.execute("SELECT COUNT(*) FROM suggestions").fetchone()[0]
    finally:
        conn.close()
    shutil.copy2(recovered_db_path, db_path)
    return {
        "method": "sqlite_recover_without_suggestions",
        "integrity_check": integrity,
        "suggestions_count": count,
        "recover_returncode": proc.returncode,
        "recover_stderr_tail": proc.stderr[-4000:],
        "recovered_sql_path": recovered_sql_path,
        "filtered_sql_path": filtered_sql_path,
        "recovered_db_path": recovered_db_path,
    }


def _quote_ident(name: str) -> str:
    return '"' + name.replace('"', '""') + '"'


def _copy_table_without_suggestions(db_path: str, stamp: str) -> dict:
    recovered_db_path = f"{db_path}.tablecopy.{stamp}.db"
    if os.path.exists(recovered_db_path):
        os.remove(recovered_db_path)
    src = sqlite3.connect(f"file:{db_path}?mode=ro", uri=True, timeout=60)
    dst = sqlite3.connect(recovered_db_path, timeout=60)
    copied_tables = []
    try:
        src.row_factory = sqlite3.Row
        dst.execute("PRAGMA foreign_keys=OFF")
        tables = src.execute(
            """
            SELECT name, sql
            FROM sqlite_master
            WHERE type='table'
              AND name NOT LIKE 'sqlite_%'
              AND name != 'suggestions'
            ORDER BY name
            """
        ).fetchall()
        for table in tables:
            if not table["sql"]:
                continue
            dst.execute(table["sql"])
        dst.executescript(SUGGESTIONS_SCHEMA_SQL)
        for table in tables:
            name = table["name"]
            columns = [row[1] for row in src.execute(f"PRAGMA table_info({_quote_ident(name)})").fetchall()]
            if not columns:
                continue
            quoted_columns = ", ".join(_quote_ident(column) for column in columns)
            placeholders = ", ".join("?" for _ in columns)
            insert_sql = f"INSERT INTO {_quote_ident(name)} ({quoted_columns}) VALUES ({placeholders})"
            cursor = src.execute(f"SELECT {quoted_columns} FROM {_quote_ident(name)}")
            total = 0
            while True:
                rows = cursor.fetchmany(1000)
                if not rows:
                    break
                dst.executemany(insert_sql, [tuple(row) for row in rows])
                total += len(rows)
            copied_tables.append({"table": name, "rows": total})
        indexes = src.execute(
            """
            SELECT name, tbl_name, sql
            FROM sqlite_master
            WHERE type='index'
              AND sql IS NOT NULL
              AND tbl_name != 'suggestions'
            ORDER BY name
            """
        ).fetchall()
        for index in indexes:
            dst.execute(index["sql"])
        triggers = src.execute(
            """
            SELECT name, tbl_name, sql
            FROM sqlite_master
            WHERE type='trigger'
              AND sql IS NOT NULL
              AND tbl_name != 'suggestions'
            ORDER BY name
            """
        ).fetchall()
        for trigger in triggers:
            dst.execute(trigger["sql"])
        views = src.execute(
            """
            SELECT name, sql
            FROM sqlite_master
            WHERE type='view'
              AND sql IS NOT NULL
            ORDER BY name
            """
        ).fetchall()
        for view in views:
            if not _statement_mentions_suggestions(view["sql"]):
                dst.execute(view["sql"])
        dst.commit()
        integrity = dst.execute("PRAGMA integrity_check").fetchone()[0]
        count = dst.execute("SELECT COUNT(*) FROM suggestions").fetchone()[0]
    finally:
        src.close()
        dst.close()
    shutil.copy2(recovered_db_path, db_path)
    return {
        "method": "table_copy_without_suggestions",
        "integrity_check": integrity,
        "suggestions_count": count,
        "recovered_db_path": recovered_db_path,
        "copied_tables": copied_tables,
    }


@app.post("/seed-admin/reindex-search")
def start_search_reindex(request: Request) -> Response:
    _require_admin(request)
    status = _reindex_status()
    if status["running"]:
        return Response(json.dumps({"ok": True, "already_running": True, **status}, ensure_ascii=False), media_type="application/json")
    with open(ADMIN_LOG_PATH, "a", encoding="utf-8") as log:
        log.write(f"\n\n=== reindex requested at {time.strftime('%Y-%m-%dT%H:%M:%SZ', time.gmtime())} ===\n")
        log.flush()
        process = subprocess.Popen(
            ["python", "-m", "argilla_server", "search-engine", "reindex"],
            stdout=log,
            stderr=subprocess.STDOUT,
            start_new_session=True,
        )
    with open(ADMIN_PID_PATH, "w", encoding="utf-8") as handle:
        handle.write(str(process.pid))
    return Response(json.dumps({"ok": True, "pid": process.pid}, ensure_ascii=False), media_type="application/json")


@app.get("/seed-admin/reindex-search")
def get_search_reindex(request: Request) -> Response:
    _require_admin(request)
    return Response(json.dumps(_reindex_status(), ensure_ascii=False), media_type="application/json")


@app.post("/seed-admin/repair-suggestions")
def repair_suggestions_table(request: Request) -> Response:
    _require_admin(request)
    db_path = _find_sqlite_db()
    stamp = time.strftime("%Y%m%dT%H%M%SZ", time.gmtime())
    backup_path = f"{db_path}.pre_suggestions_repair.{stamp}.bak"
    shutil.copy2(db_path, backup_path)

    try:
        try:
            result = _drop_and_recreate_suggestions(db_path)
        except Exception as first_exc:
            try:
                result = _recover_without_suggestions(db_path, stamp)
                result["first_method_error"] = repr(first_exc)
            except Exception as second_exc:
                result = _copy_table_without_suggestions(db_path, stamp)
                result["first_method_error"] = repr(first_exc)
                result["second_method_error"] = repr(second_exc)
    except Exception as exc:
        raise HTTPException(
            status_code=500,
            detail={
                "error": repr(exc),
                "db_path": db_path,
                "backup_path": backup_path,
            },
        )
    return Response(
        json.dumps(
            {
                "ok": True,
                "db_path": db_path,
                "backup_path": backup_path,
                **result,
            },
            ensure_ascii=False,
        ),
        media_type="application/json",
    )


app.mount("/", argilla_app)
