import sys
from typing import Any

from tqdm import tqdm


def progress_bar(*args: Any, **kwargs: Any) -> tqdm:
    """tqdm configured for reliable display in uvicorn/Windows/Docker logs."""
    # Non-TTY build logs (HF Spaces) need fixed width + ascii or bars never flush.
    is_tty = sys.stdout.isatty()
    defaults: dict[str, Any] = {
        "file": sys.stdout,
        "dynamic_ncols": is_tty,
        "ncols": None if is_tty else 100,
        "ascii": not is_tty,
        "mininterval": 2.0 if not is_tty else 0.5,
        "bar_format": "{l_bar}{bar}| {n_fmt}/{total_fmt} [{elapsed}<{remaining}, {rate_fmt}]",
    }
    defaults.update(kwargs)
    return tqdm(*args, **defaults)


def log_progress(message: str) -> None:
    """Print a status line without breaking active tqdm bars."""
    tqdm.write(message)
