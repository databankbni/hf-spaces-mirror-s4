"""Canonical ordering of song sections by their name.

Split-clip names carry a section label (e.g. "Amelo1", "Chorus2", "Ch2 Outro").
We rank them into musical order so a song's clips lay out Intro→A→B→Ch→…→Outro,
with a Bridge landing before the Outro. Keyword tests run in the listed order and
the first hit wins, so more specific / later-in-song markers ("outro", "inter")
are checked before the generic "ch" that would otherwise swallow "Ch2 Outro".
Ties (Amelo1 vs Amelo2) break on the trailing number in the label.
"""
from __future__ import annotations

import re
from typing import Optional

# (substring, rank) — scanned top-to-bottom, first substring found wins.
_KEYWORDS = [
    ("count", 0),      # 4counts / count-in
    ("intro", 10),
    ("ending", 95),
    ("outro", 90),     # before "ch" so "Ch2 Outro" ranks as an outro
    ("full", 100),
    ("bridge", 70),
    ("interlude", 60),
    ("inter", 60),     # "inter2", "Ch1 inter"
    ("refrain", 50),
    ("ref", 50),
    ("bmelo", 30),
    ("b-melo", 30),
    ("amelo", 20),
    ("a-melo", 20),
    ("chorus", 40),
    ("ch", 40),
    ("melo", 25),
    ("jump", 65),
    ("silent", 45),
    ("last", 85),
    ("wow", 45),
    ("onehalf", 45),
]
_DEFAULT_RANK = 55  # unknown section -> mid-song


def section_rank(section: Optional[str]) -> int:
    if not section:
        return _DEFAULT_RANK
    low = section.lower()
    for kw, rank in _KEYWORDS:
        if kw in low:
            return rank
    return _DEFAULT_RANK


def _trailing_number(section: Optional[str]) -> int:
    if not section:
        return 0
    nums = re.findall(r"\d+", section)
    return int(nums[-1]) if nums else 0


def sort_key(section: Optional[str], filename: str):
    """Ordering key for a clip within a song."""
    return (section_rank(section), _trailing_number(section), filename)


# short position label for scene names: "Amelo1"->"A1", "Chorus2"->"Ch2", …
_SHORT = [
    ("count", "Count"),
    ("intro", "Intro"),
    ("outro", "Outro"),
    ("bridge", "Bridge"),
    ("interlude", "Inter"),
    ("inter", "Inter"),
    ("refrain", "Ref"),
    ("ref", "Ref"),
    ("bmelo", "B"),
    ("amelo", "A"),
    ("chorus", "Ch"),
    ("ch", "Ch"),
    ("melo", "Melo"),
]


def song_key(display_name: Optional[str]) -> str:
    """Best-effort song title from a pattern/scene DisplayName.

    Cuts off the section label + "Nm" + "bpm" tail so consecutive scenes of the
    same song share a key and can be grouped, e.g.
    "inst デカっ  Intro2 4m 141bpm" -> "デカっ",  "Oh yeah 128bpm" -> "Oh yeah".
    """
    if not display_name:
        return ""
    s = display_name.strip().lstrip("-　 ")
    if s.lower().startswith("inst"):
        s = s[4:].lstrip("-　 ")
    low = s.lower()
    cut = len(s)
    for kw, _ in _KEYWORDS:            # first section keyword (not at the very start)
        idx = low.find(kw)
        if idx > 0:
            cut = min(cut, idx)
    m = re.search(r"\d+\s*m\b", s)     # "4m"
    if m:
        cut = min(cut, m.start())
    m = re.search(r"\d+\s*bpm", low)   # "141bpm"
    if m:
        cut = min(cut, m.start())
    return s[:cut].strip("-　 ") or s.strip()


def short_name(section: Optional[str]) -> str:
    """A place-only scene name (A, B, Ch, Intro…) with a trailing index kept."""
    if not section:
        return "Scene"
    low = section.lower()
    for kw, short in _SHORT:
        if kw in low:
            n = _trailing_number(section)
            return f"{short}{n}" if n else short
    # unknown section: drop the song-title prefix, keep the last token
    return section.split()[-1] if section.split() else section
