"""Parse BeatMaker3 clip file names into (section, measures, bpm).

Real-world names are messy. Representative examples from the project::

    "- inst JOY Chorus-1 16m 188bpm.wav"   -> section="Chorus-1" N=16  bpm=188
    "inst デカっ  Intro2 4m 141bpm.wav"      -> section="Intro2"   N=4   bpm=141
    "inst マグニファイ Amelo 16m 147bpm.wav"  -> section="Amelo"    N=16  bpm=147
    "Ch2 Outro 85bpm.wav"                   -> section="Ch2 Outro" N=None bpm=85
    "inst Oh yeah 128bpm.wav"               -> section=None       N=None bpm=128
    "Chorus2 8m 110bom.wav"                 -> typo "bom": bpm=110 (fuzzy)

Strategy: pull ``<N>m`` and ``<bpm>bpm`` out with tolerant regexes, then treat
whatever text sits *before* the measures/bpm token as the section label. Names
we cannot read confidently are returned with ``ok=False`` so the caller can list
them for manual handling instead of guessing.
"""
from __future__ import annotations

import os
import re
from dataclasses import dataclass
from typing import Optional

# "16m", "4 m" (tolerate a space); measure count as an integer number of bars.
_MEASURES_RE = re.compile(r"(?<![\dA-Za-z])(\d{1,3})\s*m(?![A-Za-z])")
# "188bpm", "110bom" (common typo), tolerate a space before "bpm".
_BPM_RE = re.compile(r"(\d{2,3})\s*(?:bpm|bom)\b", re.IGNORECASE)


@dataclass
class ClipName:
    filename: str
    section: Optional[str]
    measures: Optional[int]
    bpm: Optional[int]
    ok: bool
    note: str = ""


def parse(filename: str) -> ClipName:
    stem = filename
    for ext in (".wav", ".WAV", ".aif", ".aiff", ".mp3", ".m4a"):
        if stem.endswith(ext):
            stem = stem[: -len(ext)]
            break

    bpm_m = _BPM_RE.search(stem)
    bpm = int(bpm_m.group(1)) if bpm_m else None

    meas_m = _MEASURES_RE.search(stem)
    measures = int(meas_m.group(1)) if meas_m else None

    # Section = text before the first of (measures, bpm) token, cleaned up.
    cut = len(stem)
    for m in (meas_m, bpm_m):
        if m:
            cut = min(cut, m.start())
    head = stem[:cut]
    # Drop common prefixes/noise: leading "- ", "inst", and any song-title words
    # are left in; the caller decides. We only trim whitespace/dashes and a
    # leading "inst" token which is universal in this library.
    head = head.strip(" -　")
    if head.lower().startswith("inst"):
        head = head[4:].strip(" -　")
    section = head or None

    notes = []
    if bpm_m and bpm_m.group(0).lower().endswith("bom"):
        notes.append('typo "bom"->bpm')
    ok = bpm is not None and measures is not None
    if not ok:
        if bpm is None:
            notes.append("no bpm")
        if measures is None:
            notes.append("no measures")

    return ClipName(
        filename=filename,
        section=section,
        measures=measures,
        bpm=bpm,
        ok=ok,
        note="; ".join(notes),
    )


def parse_path(path: str) -> ClipName:
    return parse(os.path.basename(path))
