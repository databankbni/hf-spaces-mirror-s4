"""Path validation for filesystem access driven by network-supplied input.

gui.py used to trust every `folder`/`project`/`out_name`/`file` value it
received, which was fine when the only caller was a local double-clicked
process. Once the server is reachable over a tunnel, the same values arrive
from the network, so each one needs to be confirmed as a single path
component that can't escape the intended base directory before it's used to
build a filesystem path.
"""
from __future__ import annotations

import os


class UnsafePathError(ValueError):
    pass


def safe_child_name(name: str) -> str:
    """Validate that `name` is a single path component (no traversal, no
    absolute path, no separator), suitable for os.path.join(base, name)."""
    if not name or not isinstance(name, str):
        raise UnsafePathError("empty or invalid name")
    if name in (".", ".."):
        raise UnsafePathError(f"invalid name: {name!r}")
    if os.path.isabs(name):
        raise UnsafePathError(f"absolute path not allowed: {name!r}")
    if os.sep in name or (os.altsep and os.altsep in name):
        raise UnsafePathError(f"path separator not allowed: {name!r}")
    return name


def safe_join(base: str, *parts: str) -> str:
    """Join validated single-component parts onto base, and confirm the
    result (after resolving symlinks) stays within base."""
    base_real = os.path.realpath(base)
    result = base
    for part in parts:
        result = os.path.join(result, safe_child_name(part))
    result_real = os.path.realpath(result)
    if result_real != base_real and not result_real.startswith(base_real + os.sep):
        raise UnsafePathError(f"path escapes base: {result!r}")
    return result
