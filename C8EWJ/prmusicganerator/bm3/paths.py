"""Locate BeatMaker3's Sessions folder.

Shared by gui.py (the web API) and build_index.py (the standalone indexer) so
both resolve the same Sessions path the same way, instead of each keeping its
own copy of this logic.
"""
from __future__ import annotations

import os

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))  # tool/
AUDIO_EXT = (".wav", ".aif", ".aiff")

# where the GUI-set Sessions path is remembered (works for a bundled .app/.exe too)
USER_CFG = os.path.join(os.path.expanduser("~"), ".bm3setlist_sessions.txt")


def read_path_file(path: str):
    try:
        line = open(path, encoding="utf-8").read().strip()
        if line and not line.startswith("#"):
            return os.path.abspath(os.path.expanduser(line))
    except OSError:
        pass
    return None


def resolve_sessions() -> str:
    """Priority: env BM3_SESSIONS > GUI-set (~/.bm3setlist_sessions.txt) >
    tool/sessions_path.txt > ../BeatMaker3/Sessions."""
    env = os.environ.get("BM3_SESSIONS")
    if env and env.strip():
        return os.path.abspath(os.path.expanduser(env.strip()))
    for p in (read_path_file(USER_CFG), read_path_file(os.path.join(HERE, "sessions_path.txt"))):
        if p:
            return p
    return os.path.abspath(os.path.join(HERE, "..", "BeatMaker3", "Sessions"))


def set_sessions(path: str) -> str:
    """Persist a GUI-selected Sessions path so future runs resolve to it."""
    resolved = os.path.abspath(os.path.expanduser(path))
    try:
        with open(USER_CFG, "w", encoding="utf-8") as fh:
            fh.write(resolved)
    except OSError:
        pass
    return resolved
