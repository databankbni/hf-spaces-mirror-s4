"""
SPM LICENSE / CONTROL SERVER
============================
A small FastAPI server that the ONLINE version of the SPM Analysis app
checks in with on startup. You control every user by editing users.json
(or via the /admin endpoints) — the next time their app checks in, it obeys.

What this server controls per user (keyed by hardware ID / HWID):
  1. allowed         -> enable or disable that user's app
  2. thresholds      -> admin analysis values pushed to the app (PSR/TSR/L-L/brake/overshoot)
  3. master_version  -> which master file the app should have; app downloads if newer

Run locally:   uvicorn server:app --host 0.0.0.0 --port 8000
Deploy (Render): see DEPLOY.md in this folder.

SECURITY: set ADMIN_TOKEN below (or via the ADMIN_TOKEN env var) before deploying.
The /admin endpoints require it; the /checkin endpoint is open (apps call it).
"""

import json
import os
from pathlib import Path
from typing import Any, Dict

from fastapi import FastAPI, Header, HTTPException
from fastapi.responses import FileResponse, JSONResponse
from pydantic import BaseModel

BASE_DIR = Path(__file__).parent
USERS_FILE = BASE_DIR / "users.json"
MASTER_DIR = BASE_DIR / "master_files"
MASTER_DIR.mkdir(exist_ok=True)

# Admin token gates the /admin endpoints. CHANGE THIS before deploying,
# or set the ADMIN_TOKEN environment variable on the host.
ADMIN_TOKEN = os.environ.get("ADMIN_TOKEN", "CHANGE-ME-ADMIN-TOKEN")

app = FastAPI(title="SPM License / Control Server")


# ---------------------------------------------------------------------------
# users.json shape (created automatically on first run if missing):
# {
#   "_defaults": {                 # applied to every user unless overridden
#     "thresholds": { ... },       # global admin config pushed to all apps
#     "master_version": 1,
#     "master_file": "master_active.xlsx",
#     "min_app_version": "1.0",
#     "message": ""
#   },
#   "AB12-CD34-EF56-GH78": {       # one entry per HWID you want to control
#     "allowed": true,
#     "name": "Salem CLI",
#     "expires": "",               # "" = never; or "2026-12-31"
#     "thresholds": {},            # per-user overrides (merged over _defaults)
#     "master_version": null,      # null = use _defaults
#     "message": ""                # popup text for this user ("" = none)
#   }
# }
# ---------------------------------------------------------------------------

_DEFAULT_USERS: Dict[str, Any] = {
    "_defaults": {
        # VERBATIM PERSISTENCE-FILE SHAPE.
        # Each top-level key is the EXACT filename the app writes, and its value
        # is the EXACT JSON content of that file. The online app writes these
        # straight to disk (default.update(content)), so the keys MUST match the
        # app's *_DEFAULT dicts character-for-character. To push a change to all
        # users, edit the value here (or per-user under that user's "thresholds").
        # You only need to include the file(s)/key(s) you want to change — the app
        # keeps its baked defaults for anything you don't send.
        "thresholds": {
            "psr_analysis_persistence.json": {
                "EXCESS SPEED ALLOWED MORE THAN MPS": "2",
                "ALLOWED TIME IN SEC": "10",
                "TOTAL ALLOWED DIFFERRENCE IN M(ENTRY+EXIT)": "100",
            },
            "tsr_analysis_persistence.json": {
                "TSR ALLOWANCE-1==A": "2",
                "TSR ALLOWANCE-2==B": "1",
                "ALLOWED TIME IN SEC==C": "10",
                "TOTAL ALLOWED DIFFERRENCE IN M(ENTRY+EXIT)": "100",
            },
            "loop_line_analysis_persistence.json": {
                "L/L MPS ALLOWANCE-1==A": "1",
                "L/L MPS ALLOWANCE-2==B": "2",
                "ALLOWANCE TIME IN SEC": "5",
                "TOTAL ALLOWED DIFFERRENCE IN M(ENTRY+EXIT)": "100",
            },
            "brake_coaching_persistence.json": {
                "AT CAUTION ALLOWANCE==A": "2",
                "AT PF ENTRY ALLOWANCE==B": "2",
                "AT 120M ALLOWANCE==C": "3",
                "AT 60M ALLOWANCE==D": "2",
                "AT CAUTION IN KMPH": "50",
                "AT PF": "40",
                "AT 120M": "15",
                "AT 60M": "10",
            },
            "brake_goods_persistence.json": {
                "AT CAUTION ALLOWANCE==E": "2",
                "AT 120M ALLOWANCE==F": "5",
                "AT 60M ALLOWANCE==G": "3",
                "AT CAUTION IN KMPH": "30",
                "AT 120M": "5",
                "AT 60M": "2",
            },
            "punc_curve_persistence.json": {
                "ACCELERATION IN M/SEC^2": "0.2",
                "DECELERATION IN M/SEC^2": "0.1",
            },
            "brake_decel_persistence.json": {
                "DECELERATION IN M/SEC^2": "0.3",
            },
            "overshoot_persistence.json": {
                "OVER SHOT SPEED ALLOWED": "3",
                "ALLOWED TIME IN SEC": "10",
            },
        },
        "master_version": 5,
        "master_file": "master_active.xlsx",
        "min_app_version": "1.0",
        # ----- APP AUTO-UPDATE NOTICE -----
        # When you release a new .exe: bump latest_version here and set the
        # download_url to wherever you uploaded the new .exe (Google Drive share
        # link, a Hugging Face file URL, your website, etc.). Every app whose own
        # APP_VERSION is OLDER than latest_version shows a popup with a Download
        # button on next startup. Leave download_url "" to disable the notice.
        "latest_version": "1.0",
        "download_url": "",
        "update_message": "A new version of the SPM Analysis app is available.",
        "message": "",
    },

    # ======================================================================
    # REGISTERED USERS - one block per user's Device ID (HWID).
    # ----------------------------------------------------------------------
    # TO REGISTER A NEW USER: copy the template block below, paste it here,
    # replace the KEY with the user's real Device ID (the XXXX-XXXX-XXXX-XXXX
    # they send you from the ACCESS DISABLED window), set "name", then push:
    #     git add server.py && git commit -m "Register <name>" && git push hf main
    #
    # TO DISABLE A USER later: change their "allowed": True  ->  False, push.
    #   (Their app is blocked on next open, even if they have the password.)
    # TO SET AN EXPIRY: "expires": "2026-12-31"  ("" = never).
    # ======================================================================

    # ---- TEMPLATE (copy this block; do NOT leave this placeholder active) ----
    # "XXXX-XXXX-XXXX-XXXX": {
    #     "allowed": True,          # False = block this user
    #     "name": "User name / station",
    #     "expires": "",            # "" = never; or "2026-12-31"
    #     "thresholds": {},         # per-user setting overrides (usually leave {})
    #     "master_version": None,   # None = use the default master version
    #     "message": "",            # one-time popup text for this user
    # },

    # ---- REAL USERS BELOW ----
    "B1E3-D039-0EDA-D9D2": {
        "allowed": True,
        "name": "CHANDRAMOHAN.G",
        "expires": "",
        "thresholds": {},
        "master_version": None,
        "message": "",
    },
    "AC54-A4BE-B4C6-0A31": {
        "allowed": True,
        "name": "G.SANTHAKUMAR",
        "expires": "",
        "thresholds": {},
        "master_version": None,
        "message": "",
    },
    "F53C-A7A3-A713-C412": {
        "allowed": True,
        "name": "NATARAJAGANESH",
        "expires": "",
        "thresholds": {},
        "master_version": None,
        "message": "",
    },
    "CA63-D6C5-1C71-839E": {
        "allowed": True,
        "name": "S.MIUTHUKUMAR",
        "expires": "",
        "thresholds": {},
        "master_version": None,
        "message": "",
    },
    "DF1F-ED76-39B1-FA59": {
        "allowed": True,
        "name": "K.SAAVANAN",
        "expires": "",
        "thresholds": {},
        "master_version": None,
        "message": "",
    },
    "4BBD-39BF-6FDC-44F3": {
        "allowed": False,
        "name": "LAPTOP",
        "expires": "",
        "thresholds": {},
        "master_version": None,
        "message": "",
    },
}


def _load_users() -> Dict[str, Any]:
    if not USERS_FILE.exists():
        USERS_FILE.write_text(json.dumps(_DEFAULT_USERS, indent=2), encoding="utf-8")
        return json.loads(json.dumps(_DEFAULT_USERS))
    return json.loads(USERS_FILE.read_text(encoding="utf-8"))


def _save_users(data: Dict[str, Any]) -> None:
    USERS_FILE.write_text(json.dumps(data, indent=2), encoding="utf-8")


def _merge(base: Dict[str, Any], override: Dict[str, Any]) -> Dict[str, Any]:
    """Shallow-deep merge: override wins; nested dicts merged one level down."""
    out = json.loads(json.dumps(base))
    for k, v in (override or {}).items():
        if isinstance(v, dict) and isinstance(out.get(k), dict):
            out[k] = {**out[k], **v}
        else:
            out[k] = v
    return out


def _check_admin(token: str | None) -> None:
    if token != ADMIN_TOKEN:
        raise HTTPException(status_code=401, detail="Bad admin token")


# ---------------------------------------------------------------------------
# CHECK-IN  — the app calls this on startup.
# ---------------------------------------------------------------------------
class CheckinRequest(BaseModel):
    hwid: str
    app_version: str = "1.0"


@app.post("/checkin")
def checkin(req: CheckinRequest):
    users = _load_users()
    defaults = users.get("_defaults", {})
    user = users.get(req.hwid)

    # Unknown HWID -> not allowed (you must add it on the server to grant access).
    if user is None:
        return JSONResponse({
            "allowed": False,
            "reason": "This device is not registered. Send your Device ID to the administrator.",
            "hwid": req.hwid,
        })

    if not user.get("allowed", False):
        return {"allowed": False,
                "reason": user.get("message") or "Access disabled by administrator.",
                "hwid": req.hwid}

    # Expiry check (string "YYYY-MM-DD"; "" = never).
    expires = (user.get("expires") or "").strip()
    if expires:
        import datetime
        try:
            if datetime.date.today() > datetime.date.fromisoformat(expires):
                return {"allowed": False,
                        "reason": f"License expired on {expires}.", "hwid": req.hwid}
        except ValueError:
            pass  # malformed date -> ignore expiry rather than lock out

    # Effective config = defaults merged with per-user overrides.
    thresholds = _merge(defaults.get("thresholds", {}), user.get("thresholds", {}))
    master_version = user.get("master_version") or defaults.get("master_version", 1)
    master_file = defaults.get("master_file", "master_active.xlsx")

    return {
        "allowed": True,
        "hwid": req.hwid,
        "name": user.get("name", ""),
        "message": user.get("message", ""),
        "thresholds": thresholds,
        "master_version": master_version,
        "master_file": master_file,
        "master_url": f"/master/{master_file}",
        "min_app_version": defaults.get("min_app_version", "1.0"),
        # App auto-update notice (per-user override allowed, else _defaults).
        "latest_version": user.get("latest_version") or defaults.get("latest_version", "1.0"),
        "download_url": user.get("download_url") or defaults.get("download_url", ""),
        "update_message": user.get("update_message") or defaults.get("update_message", ""),
    }


# ---------------------------------------------------------------------------
# MASTER FILE download — app fetches this if its master_version is older.
# ---------------------------------------------------------------------------
@app.get("/master/{filename}")
def get_master(filename: str):
    # Prevent path traversal; only serve plain filenames from master_files/.
    safe = os.path.basename(filename)
    path = MASTER_DIR / safe
    if not path.exists():
        raise HTTPException(status_code=404, detail="Master file not found")
    return FileResponse(str(path))


# ---------------------------------------------------------------------------
# ADMIN endpoints — you call these (with the admin token) to control users.
# You can also just hand-edit users.json and restart; these are conveniences.
# ---------------------------------------------------------------------------
@app.get("/admin/users")
def admin_list(x_admin_token: str | None = Header(default=None)):
    _check_admin(x_admin_token)
    return _load_users()


class SetUserRequest(BaseModel):
    hwid: str
    allowed: bool = True
    name: str = ""
    expires: str = ""
    message: str = ""
    thresholds: Dict[str, Any] = {}
    master_version: Any = None


@app.post("/admin/set_user")
def admin_set_user(req: SetUserRequest, x_admin_token: str | None = Header(default=None)):
    _check_admin(x_admin_token)
    users = _load_users()
    users[req.hwid] = {
        "allowed": req.allowed,
        "name": req.name,
        "expires": req.expires,
        "message": req.message,
        "thresholds": req.thresholds,
        "master_version": req.master_version,
    }
    _save_users(users)
    return {"ok": True, "hwid": req.hwid}


@app.post("/admin/disable/{hwid}")
def admin_disable(hwid: str, x_admin_token: str | None = Header(default=None)):
    _check_admin(x_admin_token)
    users = _load_users()
    if hwid in users:
        users[hwid]["allowed"] = False
        _save_users(users)
        return {"ok": True, "hwid": hwid, "allowed": False}
    raise HTTPException(status_code=404, detail="HWID not found")


@app.post("/admin/enable/{hwid}")
def admin_enable(hwid: str, x_admin_token: str | None = Header(default=None)):
    _check_admin(x_admin_token)
    users = _load_users()
    if hwid in users:
        users[hwid]["allowed"] = True
        _save_users(users)
        return {"ok": True, "hwid": hwid, "allowed": True}
    raise HTTPException(status_code=404, detail="HWID not found")


# ---------------------------------------------------------------------------
# ERROR REPORTS — the ONLINE app auto-POSTs a crash report here so users never
# have to note or send anything. Open endpoint (apps call it, like /checkin).
# Reports are appended to error_reports.jsonl; read them via /admin/errors.
# ---------------------------------------------------------------------------
ERRORS_FILE = BASE_DIR / "error_reports.jsonl"


class ErrorReport(BaseModel):
    hwid: str = ""
    app_version: str = ""
    where: str = ""
    traceback: str = ""


@app.post("/report_error")
def report_error(req: ErrorReport):
    import datetime
    rec = {
        "ts": datetime.datetime.utcnow().isoformat() + "Z",
        "hwid": req.hwid,
        "app_version": req.app_version,
        "where": req.where,
        "traceback": (req.traceback or "")[:8000],
    }
    try:
        with ERRORS_FILE.open("a", encoding="utf-8") as f:
            f.write(json.dumps(rec) + "\n")
    except Exception:
        pass
    return {"ok": True}


@app.get("/admin/errors")
def admin_errors(limit: int = 100, x_admin_token: str | None = Header(default=None)):
    """Return the most recent error reports (newest last). Admin-token gated."""
    _check_admin(x_admin_token)
    if not ERRORS_FILE.exists():
        return {"count": 0, "reports": []}
    lines = ERRORS_FILE.read_text(encoding="utf-8").splitlines()
    tail = lines[-max(1, min(limit, 1000)):]
    reports = []
    for ln in tail:
        try:
            reports.append(json.loads(ln))
        except Exception:
            continue
    return {"count": len(reports), "reports": reports}


@app.get("/")
def root():
    return {"service": "SPM License / Control Server", "status": "ok"}
