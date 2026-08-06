"""Generate BeatMaker3 clips + scenes into a `.bm3` project by clone-and-mutate.

For each split-audio clip in a song folder we:
  * clone a working ``AudioPattern`` (with its ``SampleSource`` child) into the
    audio track, then set its sample path, tempo (from the file name), sample
    length (from the wav header) and pattern length (= N bars from the name);
  * clone a working ``Scene`` into the engine, set its section-length to N bars
    and point its audio-track slot at the new pattern.

Cloning a known-good object means we inherit every field BeatMaker3 expects and
only touch the handful that vary, which keeps the file valid and byte-exact
elsewhere. IDs (PatternID / SceneID / Order) are freshly allocated to avoid
collisions. Nothing is overwritten in place: output goes to a new file.
"""
from __future__ import annotations

import os
import wave
from dataclasses import dataclass
from typing import List, Optional

from .codec import Field, WIRE_VARINT
from .filename import ClipName, parse
from .model import Document, Obj

FF = 0xFFFFFFFFFFFFFFFF  # "-1" sentinel used for "no pattern" in scene refs


# ---------------------------------------------------------------- helpers

def ticks_per_bar(engine: Obj) -> int:
    ppqn = int(engine.get_num("Engine::PPQN") or 960)
    signum = int(engine.get_num("Engine::SigNum") or 4)
    return ppqn * signum


def posix_rel(full: str, base: str) -> str:
    """Relative path with forward slashes — BeatMaker3 (iOS) stores SamplePaths
    as posix, so on Windows we must not emit backslashes."""
    return os.path.relpath(full, base).replace(os.sep, "/")


def wav_info(path: str):
    """(frames, sample_rate) of a wav, or (None, None) if unreadable."""
    try:
        with wave.open(path, "rb") as w:
            return w.getnframes(), w.getframerate()
    except Exception:
        return None, None


def wav_frames(path: str) -> Optional[int]:
    return wav_info(path)[0]


def effective_bars(measures, bpm, frames, rate, signum: int = 4):
    """The clip's bar count: explicit ``Nm`` if present, else estimated from the
    audio length and bpm (frames/rate seconds × bpm/60 beats ÷ beats-per-bar).
    Returns None when it cannot be determined (no bpm / unreadable wav)."""
    if measures is not None:
        return measures
    if not (bpm and frames and rate):
        return None
    beats = (frames / rate) * (bpm / 60.0)
    return max(1, round(beats / signum))


def _audio_ref_tuple(scene_field: Field) -> Optional[Field]:
    """Return the scene ref tuple (f4) that carries an audio pattern id.

    In a scene that plays an audio pattern, exactly one f4 tuple has its 5th
    varint (fnum 5) set to a real pattern id (!= -1); that is the audio slot.
    """
    for c in scene_field.children:
        if c.fnum == 4 and c.parsed:
            for cc in c.children:
                if cc.fnum == 5 and cc.wtype == WIRE_VARINT and cc.varint != FF:
                    return c
    return None


def _ref_tuple_by_slot(scene_field: Field, slot: int) -> Optional[Field]:
    """Return the f4 tuple for a given track slot (fnum 1 == slot).

    Works even when the slot is blanked (pattern id == -1), unlike
    _audio_ref_tuple which keys off a live pattern id.
    """
    for c in scene_field.children:
        if c.fnum == 4 and c.parsed:
            for cc in c.children:
                if cc.fnum == 1 and cc.wtype == WIRE_VARINT and cc.varint == slot:
                    return c
    return None


def _set_tuple_pattern(ref_tuple: Field, pattern_id: int) -> None:
    for cc in ref_tuple.children:
        if cc.fnum == 5 and cc.wtype == WIRE_VARINT:
            cc.varint = pattern_id
            return
    raise RuntimeError("ref tuple has no pattern slot (fnum 5)")


# ---------------------------------------------------------------- generator

@dataclass
class ClipResult:
    clip: ClipName
    pattern_id: int
    scene_id: int
    frames: int


@dataclass
class GenReport:
    added: List[ClipResult]
    skipped: List[ClipName]


class Generator:
    def __init__(self, doc: Document):
        self.doc = doc
        self.engine = doc.find_first("BMEngine")
        self.audio_track = doc.find_first("AudioTrack")
        if not self.engine or not self.audio_track:
            raise RuntimeError("project missing BMEngine/AudioTrack")
        self.tpb = ticks_per_bar(self.engine)

        patterns = doc.objects_of_type("AudioPattern")
        scenes = doc.objects_of_type("Scene")
        if not patterns:
            raise RuntimeError("no AudioPattern to use as template")
        # template pattern: a simple split clip; template scene: one that plays a pattern
        self.tmpl_pattern = self._pick_pattern_template(patterns)
        self.tmpl_scene = self._pick_scene_template(scenes)
        # audio-track slot index, read from the template scene's live audio tuple
        audio = _audio_ref_tuple(self.tmpl_scene.field)
        self.audio_slot = next(cc.varint for cc in audio.children
                               if cc.fnum == 1 and cc.wtype == WIRE_VARINT)

        self.next_pid = max(int(p.get_num("Pattern::PatternID")) for p in patterns) + 1
        self.next_sid = max(int(s.get_num("Scene::SceneID")) for s in scenes) + 1
        self.next_order = int(max(
            (p.get_num("Object::Order") or 0) for p in patterns
        )) + 1
        self.next_scene_order = int(max(
            (s.get_num("Object::Order") or 0) for s in scenes
        )) + 1

    def _pick_pattern_template(self, patterns: List[Obj]) -> Obj:
        # prefer a short, single-sample pattern (small bar count) as a clean base
        best = None
        for p in patterns:
            bars = p.get_num("Pattern::DurationBars") or 999
            if best is None or bars < (best.get_num("Pattern::DurationBars") or 999):
                best = p
        return best

    def _pick_scene_template(self, scenes: List[Obj]) -> Obj:
        for s in scenes:
            if _audio_ref_tuple(s.field) is not None:
                return s
        raise RuntimeError("no scene references an audio pattern to use as template")

    # -- shared value application (content, not identity) ---------------
    def _apply_clip_values(self, node: Field, clip: ClipName, rel_path: str, frames: int) -> None:
        ap = Obj(node)
        bars = clip.measures
        ap.set_num("Pattern::DurationBars", bars)
        ap.set_num("Pattern::Duration", bars * self.tpb)
        stem = clip.filename[:-4] if clip.filename.lower().endswith(".wav") else clip.filename
        ap.set_str("Object::DisplayName", stem)

        ss = Obj(next(c for c in node.children if _is_type(c, "SampleSource")))
        ss.set_str("SampleSource::SamplePath", rel_path)
        ss.set_num("SampleSource::Tempo", clip.bpm)
        ss.set_num("SampleSource::SampleStart", 0)
        ss.set_num("SampleSource::SampleEnd", frames)
        ss.set_num("SampleSource::LoopStart", 0)
        ss.set_num("SampleSource::LoopEnd", frames)
        ss.set_str("Object::DisplayName", clip.filename)

    # -- build one clip (new pattern) -----------------------------------
    def _make_pattern(self, clip: ClipName, rel_path: str, frames: int) -> int:
        pid = self.next_pid
        self.next_pid += 1
        node = self.tmpl_pattern.field.clone()
        self._apply_clip_values(node, clip, rel_path, frames)
        ap = Obj(node)
        ap.set_num("Pattern::PatternID", pid)
        ap.set_num("Object::Order", self.next_order); self.next_order += 1
        ap.set_str("Object::Name", f"ptrn{pid}")
        Obj(next(c for c in node.children if _is_type(c, "SampleSource"))).set_str("Object::Name", f"s{pid}")
        _insert_after_last_type(self.audio_track.field, "AudioPattern", node)
        return pid

    # -- reuse an existing (editable) pattern: swap its content ----------
    def swap_pattern(self, pattern_id: int, clip: ClipName, rel_path: str, frames: int) -> int:
        target = None
        for p in self.doc.objects_of_type("AudioPattern"):
            if int(p.get_num("Pattern::PatternID")) == pattern_id:
                target = p
                break
        if target is None:
            raise KeyError(f"no AudioPattern with PatternID {pattern_id}")
        self._apply_clip_values(target.field, clip, rel_path, frames)  # keeps identity
        return pattern_id

    def add_scene(self, pattern_id: int, bars: int, name: str, order: Optional[int] = None) -> int:
        sid = self.next_sid
        self.next_sid += 1
        node = self.tmpl_scene.field.clone()
        sc = Obj(node)
        sc.set_num("Scene::SceneID", sid)
        sc.set_num("Scene::DurationBars", bars)
        sc.set_num("Scene::Duration", bars * self.tpb)
        if order is None:
            order = self.next_scene_order; self.next_scene_order += 1
        sc.set_num("Object::Order", order)
        sc.set_str("Object::DisplayName", name)
        sc.set_str("Object::Name", f"s{sid}")

        _set_tuple_pattern(_ref_tuple_by_slot(node, self.audio_slot), pattern_id)
        _insert_after_last_type(self.engine.field, "Scene", node)
        return sid

    def add_blank(self, order: Optional[int] = None, name: str = "ブランク") -> int:
        """Add an empty (no pattern) scene, e.g. a spacer between songs."""
        sid = self.next_sid
        self.next_sid += 1
        node = self.tmpl_scene.field.clone()
        sc = Obj(node)
        sc.set_num("Scene::SceneID", sid)
        sc.set_num("Scene::DurationBars", 1)
        sc.set_num("Scene::Duration", 0)
        if order is None:
            order = self.next_scene_order; self.next_scene_order += 1
        sc.set_num("Object::Order", order)
        sc.set_str("Object::DisplayName", name)
        sc.set_str("Object::Name", f"s{sid}")
        # blank every track slot so the scene plays nothing
        for c in node.children:
            if c.fnum == 4 and c.parsed:
                for cc in c.children:
                    if cc.fnum == 5 and cc.wtype == WIRE_VARINT:
                        cc.varint = FF
        _insert_after_last_type(self.engine.field, "Scene", node)
        return sid

    def _make_scene(self, clip: ClipName, pattern_id: int, name: str) -> int:
        return self.add_scene(pattern_id, clip.measures, name)

    def add_song_folder(self, folder: str, session_dir: str,
                        strip_prefix: Optional[str] = None) -> GenReport:
        added: List[ClipResult] = []
        skipped: List[ClipName] = []
        for fn in sorted(os.listdir(folder)):
            if not fn.lower().endswith((".wav", ".aif", ".aiff")):
                continue
            clip = parse(fn)
            full = os.path.join(folder, fn)
            frames = wav_frames(full)
            if not clip.ok or frames is None:
                if frames is None and clip.note == "":
                    clip.note = "unreadable wav"
                skipped.append(clip)
                continue
            rel_path = posix_rel(full, session_dir)
            pid = self._make_pattern(clip, rel_path, frames)
            scene_name = _scene_name(clip.section, strip_prefix)
            sid = self._make_scene(clip, pid, scene_name)
            added.append(ClipResult(clip, pid, sid, frames))
        return GenReport(added, skipped)


def _insert_after_last_type(parent: Field, type_name: str, node: Field) -> None:
    """Insert node right after the last existing child of the same type.

    Keeps like objects grouped (BeatMaker3 dispatches by the type-name string,
    but grouping matches how the app writes files and is the safe default).
    """
    last = -1
    for i, c in enumerate(parent.children):
        if _is_type(c, type_name):
            last = i
    if last < 0:
        parent.children.append(node)
    else:
        parent.children.insert(last + 1, node)


def save_session(doc: Document, sessions_dir: str, name: str) -> str:
    """Write the project as a proper BeatMaker3 session folder.

    BeatMaker3's "Load Session" reads the `.bm3` whose name matches the session
    *folder* name, so a valid session is `<sessions_dir>/<name>/<name>.bm3`.
    Placing the folder directly under Sessions keeps the `../<song folder>/…`
    relative sample paths resolving exactly as in the source session.
    """
    folder = os.path.join(sessions_dir, name)
    os.makedirs(folder, exist_ok=True)
    path = os.path.join(folder, f"{name}.bm3")
    doc.save(path)
    Document.load(path).encode()  # self-check: re-parses & round-trips
    return path


def _is_type(field: Field, type_name: str) -> bool:
    if field.wtype != 2 or not field.parsed or not field.children:
        return False
    c0 = field.children[0]
    return c0.fnum == 1 and c0.wtype == 2 and c0.data == type_name.encode()


def _scene_name(section: Optional[str], strip_prefix: Optional[str]) -> str:
    name = section or "Scene"
    if strip_prefix and name.startswith(strip_prefix):
        name = name[len(strip_prefix):].strip(" -　")
    return name or (section or "Scene")


# ---------------------------------------------------------------- CLI

def main(argv=None):
    import argparse

    ap = argparse.ArgumentParser(description="Add a song folder's clips to a .bm3 project")
    ap.add_argument("project", help="input .bm3")
    ap.add_argument("folder", help="song folder containing split wavs")
    ap.add_argument("-o", "--output", required=True, help="output .bm3 (must differ from input)")
    ap.add_argument("--strip", default=None, help="prefix to strip from scene names (e.g. song title)")
    args = ap.parse_args(argv)

    if os.path.abspath(args.project) == os.path.abspath(args.output):
        ap.error("output must differ from input (never overwrite the source project)")

    doc = Document.load(args.project)
    session_dir = os.path.dirname(os.path.abspath(args.project))
    gen = Generator(doc)
    report = gen.add_song_folder(os.path.abspath(args.folder), session_dir, strip_prefix=args.strip)

    print(f"template pattern: {gen.tmpl_pattern.get_str('Object::DisplayName')!r}")
    print(f"ticks/bar: {gen.tpb}")
    print(f"\nADDED {len(report.added)} clips:")
    for r in report.added:
        print(f"  PID{r.pattern_id:<4} SID{r.scene_id:<4} {r.clip.measures}bar {r.clip.bpm}bpm  {r.frames}frames  {r.clip.filename}")
    if report.skipped:
        print(f"\nSKIPPED {len(report.skipped)} (manual):")
        for c in report.skipped:
            print(f"  {c.filename}   ({c.note})")

    doc.save(args.output)
    # self-check: output must re-parse and round-trip
    Document.load(args.output).encode()
    print(f"\nwrote {args.output} ({os.path.getsize(args.output)} bytes)")


if __name__ == "__main__":
    main()
