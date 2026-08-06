"""Reusable setlist builder: turn a spec into a BeatMaker3 session.

A spec is plain data (JSON-friendly) so both the CLI and the GUI feed the same
engine::

    spec = {
      "out_name": "SP JOY セットリスト",
      "insert_blanks": True,
      "preserve_substr": ["BIBLE", "ソラトリ", "Oh yeah"],
      "items": [
        {"kind": "song",  "label": "1", "folder": "らっぱっぱ",
         "clips": ["inst ラッパッパ Amelo1 16m 160bpm.wav", ...]},  # or omit -> all parseable
        {"kind": "fixed", "name": "Bible"},
        {"kind": "fixed", "name": "けんきん"},
        ...
      ],
    }

Rules enforced (all validated on-device):
  * clips are SWAPPED onto existing editable pattern slots (never add patterns);
  * scene order set via Object::Order in spec order, sections auto-sorted;
  * a blank spacer scene is inserted between items (not between two fixed ones);
  * old scenes are parked (blanked, pushed to the back).
"""
from __future__ import annotations

import os
import unicodedata
from typing import Dict, List, Optional


def _nfc(s: str) -> str:
    return unicodedata.normalize("NFC", s or "")

from .codec import WIRE_VARINT
from .filename import parse
from .generate import FF, Generator, effective_bars, posix_rel, save_session, wav_frames, wav_info
from .model import Document, Obj
from .paths import AUDIO_EXT
from .pathsafe import safe_child_name, safe_join
from .sections import short_name, song_key, sort_key

PARK_ORDER_BASE = 100000


def _slot_tuple_map(scene_field, slot):
    for c in scene_field.children:
        if c.fnum == 4 and c.parsed:
            d = {cc.fnum: cc for cc in c.children if cc.wtype == WIRE_VARINT}
            if d.get(1) is not None and d[1].varint == slot:
                return d
    return None


def _blank_existing_scene(scene_obj: Obj, slot: int) -> None:
    d = _slot_tuple_map(scene_obj.field, slot)
    if d and 5 in d:
        d[5].varint = FF


def _scene_pid(scene_obj: Obj, slot: int) -> Optional[int]:
    d = _slot_tuple_map(scene_obj.field, slot)
    if d and 5 in d and d[5].varint != FF:
        return d[5].varint
    return None


def detect_slot(doc: Document) -> int:
    for s in doc.objects_of_type("Scene"):
        for c in s.field.children:
            if c.fnum == 4 and c.parsed:
                m = {cc.fnum: cc for cc in c.children if cc.wtype == WIRE_VARINT}
                if m.get(5) is not None and m[5].varint != FF and 1 in m:
                    return m[1].varint
    raise RuntimeError("could not detect audio track slot")


def read_arrangement(doc: Document) -> List[Dict]:
    """The current arranger contents (scenes below the park line, in order)."""
    slot = detect_slot(doc)
    pat_name = {int(p.get_num("Pattern::PatternID")): (p.get_str("Object::DisplayName") or "")
                for p in doc.objects_of_type("AudioPattern")}
    rows = []
    for s in doc.objects_of_type("Scene"):
        order = s.get_num("Object::Order")
        if order is None or order >= PARK_ORDER_BASE:
            continue
        pid = _scene_pid(s, slot)
        song = pat_name.get(pid, "") if pid is not None else ""
        rows.append({
            "scene_id": int(s.get_num("Scene::SceneID")),
            "order": order,
            "name": s.get_str("Object::DisplayName") or "",
            "bars": s.get_num("Scene::DurationBars"),
            "pid": pid,
            "song": song,
            "song_key": song_key(song) if pid is not None else "",
            "kind": "blank" if pid is None else "scene",
        })
    rows.sort(key=lambda r: r["order"])
    return rows


def build_arrangement(doc: Document, sessions_dir: str, spec: Dict,
                       clip_metadata: Optional[Dict] = None) -> Dict:
    """Edit-in-place model: keep existing scenes, insert new clips, reorder.

    spec["items"] is the desired ordered arranger, each item one of::
        {"kind": "keep",  "scene_id": N}          # existing scene, kept
        {"kind": "clip",  "folder": F, "file": FN}  # new clip -> swap onto a slot
        {"kind": "blank"}                          # spacer
    Kept scenes' patterns are never overwritten, so Bible/けんきん stay intact.

    clip_metadata: optional ``{(folder, file): (frames, rate)}`` lookup used
    instead of reading the real wav header off disk. The generated `.bm3`
    only ever stores a relative path string + frame count/rate — never the
    audio bytes — so a deployment that has just the JSON index (e.g. a
    Hugging Face Space with no access to the actual Mac audio library) can
    still generate correct sessions by supplying this map. When None (the
    default, used by the local Mac GUI), frames/rate are read live from disk.
    """
    gen = Generator(doc)
    slot = gen.audio_slot
    preserve = spec.get("preserve_substr", [])
    out_name = spec["out_name"]
    out_dir = os.path.join(sessions_dir, out_name)
    os.makedirs(out_dir, exist_ok=True)

    scenes = {int(s.get_num("Scene::SceneID")): s for s in doc.objects_of_type("Scene")}
    items = spec["items"]
    keep_ids = {it["scene_id"] for it in items if it["kind"] == "keep"}

    # patterns played by kept scenes must be preserved from swapping
    used_pids = {_scene_pid(scenes[i], slot) for i in keep_ids if i in scenes} - {None}

    def is_preserved(name):
        return any(sub in (name or "") for sub in preserve)

    spare_pids = sorted(
        pid for p in doc.objects_of_type("AudioPattern")
        for pid in [int(p.get_num("Pattern::PatternID"))]
        if pid not in used_pids and not is_preserved(p.get_str("Object::DisplayName")))

    # park every scene that is not being kept
    for i, (sid, s) in enumerate(scenes.items()):
        if sid in keep_ids:
            continue
        s.set_num("Object::Order", PARK_ORDER_BASE + i)
        _blank_existing_scene(s, slot)

    order = 0
    arrangement, skipped, errors = [], [], []
    for it in items:
        kind = it["kind"]
        if kind == "keep":
            s = scenes.get(it["scene_id"])
            if not s:
                errors.append(f"scene {it['scene_id']} not found")
                continue
            s.set_num("Object::Order", order)
            arrangement.append({"order": order, "name": s.get_str("Object::DisplayName") or "",
                                "kind": "blank" if _scene_pid(s, slot) is None else "keep"})
        elif kind == "blank":
            gen.add_blank(order=order)
            arrangement.append({"order": order, "name": "—", "kind": "blank"})
        elif kind == "clip":
            folder = safe_join(sessions_dir, it["folder"])
            full = os.path.join(folder, safe_child_name(it["file"]))
            if clip_metadata is not None:
                frames, rate = clip_metadata.get((it["folder"], it["file"]), (None, None))
            else:
                frames, rate = wav_info(full)
            clip = parse(it["file"])
            bars = effective_bars(clip.measures, clip.bpm, frames, rate)
            if bars is None or not frames:
                skipped.append({"file": it["file"], "note": clip.note or "unreadable"})
                continue
            clip.measures = bars
            if not spare_pids:
                errors.append("ran out of reusable pattern slots")
                continue
            pid = spare_pids.pop(0)
            rel = posix_rel(full, out_dir)
            gen.swap_pattern(pid, clip, rel, frames)
            name = it.get("name") or short_name(clip.section)
            gen.add_scene(pid, clip.measures, name, order=order)
            arrangement.append({"order": order, "name": name, "kind": "clip",
                                "pid": pid, "bars": clip.measures, "bpm": clip.bpm})
        order += 1

    path = save_session(doc, sessions_dir, out_name)
    return {"path": path, "arrangement": arrangement, "skipped": skipped, "errors": errors,
            "patterns": len(doc.objects_of_type("AudioPattern")),
            "scenes": len(doc.objects_of_type("Scene"))}


def list_projects(sessions_dir: str) -> List[str]:
    """Session folders that contain a matching `<name>.bm3` (loadable projects)."""
    if not os.path.isdir(sessions_dir):
        return []
    out = []
    for name in sorted(os.listdir(sessions_dir)):
        d = os.path.join(sessions_dir, name)
        bm3 = os.path.join(d, f"{name}.bm3")
        if os.path.isdir(d) and os.path.isfile(bm3):
            out.append(name)
    return out


def list_song_folders(sessions_dir: str) -> List[Dict]:
    """Session folders that contain at least one audio clip."""
    if not os.path.isdir(sessions_dir):
        return []
    out = []
    for name in sorted(os.listdir(sessions_dir)):
        d = os.path.join(sessions_dir, name)
        if not os.path.isdir(d):
            continue
        wavs = [f for f in os.listdir(d) if f.lower().endswith(AUDIO_EXT)]
        if wavs:
            out.append({"name": name, "count": len(wavs)})
    return out


def clip_rows(sessions_dir: str, folder_name: str) -> List[Dict]:
    """JSON-friendly parsed clip rows for one song folder (dict shape, used by
    the GUI API and the index builder). See list_clips() for the tuple-shaped
    variant build()/build_index() consumers rely on instead.

    Includes frames/rate (from the wav header, not the audio itself) so a
    metadata-only deployment can generate sessions via build_arrangement's
    clip_metadata without ever touching the actual audio file — see there."""
    folder = safe_join(sessions_dir, folder_name)
    rows = []
    for fn in sorted(os.listdir(folder)):
        if not fn.lower().endswith(AUDIO_EXT):
            continue
        c = parse(fn)
        frames, rate = wav_info(os.path.join(folder, fn))
        bars = effective_bars(c.measures, c.bpm, frames, rate)
        derived = c.measures is None and bars is not None
        rows.append({
            "file": fn, "section": c.section, "short": short_name(c.section),
            "n": bars, "bpm": c.bpm, "ok": bars is not None,
            "derived": derived, "note": c.note,
            "frames": frames, "rate": rate,
        })
    rows.sort(key=lambda r: sort_key(r["section"], r["file"]))
    return rows


def build_index(sessions_dir: str) -> Dict:
    """Snapshot of Sessions as JSON: every project's current arrangement plus
    every song folder's parsed clips. Consumed by the Mac-side indexer CLI and
    exposed via the GUI's /api/index for the frontend's fast default view."""
    import datetime

    projects = []
    for name in list_projects(sessions_dir):
        try:
            doc = Document.load(os.path.join(sessions_dir, name, f"{name}.bm3"))
            arrangement = read_arrangement(doc)
        except Exception as e:
            arrangement = None
            projects.append({"name": name, "arrangement": arrangement, "error": str(e)})
            continue
        projects.append({"name": name, "arrangement": arrangement})

    folders = [
        {"name": f["name"], "count": f["count"], "clips": clip_rows(sessions_dir, f["name"])}
        for f in list_song_folders(sessions_dir)
    ]

    return {
        "generated_at": datetime.datetime.now().astimezone().isoformat(),
        "sessions_path": sessions_dir,
        "projects": projects,
        "folders": folders,
    }


def clip_metadata_from_index(index: Dict) -> Dict:
    """Build the {(folder, file): (frames, rate)} map build_arrangement's
    clip_metadata expects, from a JSON index produced by build_index()."""
    out = {}
    for f in index.get("folders", []):
        for c in f.get("clips", []):
            out[(f["name"], c["file"])] = (c.get("frames"), c.get("rate"))
    return out


def list_clips(folder: str):
    """Return (ok_clips_sorted, skipped) for a folder, each entry (clip, path, frames)."""
    ok, skip = [], []
    for fn in sorted(os.listdir(folder)):
        if not fn.lower().endswith((".wav", ".aif", ".aiff")):
            continue
        c = parse(fn)
        full = os.path.join(folder, fn)
        fr = wav_frames(full)
        (ok if (c.ok and fr) else skip).append((c, full, fr))
    ok.sort(key=lambda t: sort_key(t[0].section, t[0].filename))
    return ok, skip


def build(doc: Document, sessions_dir: str, spec: Dict) -> Dict:
    gen = Generator(doc)
    slot = gen.audio_slot
    out_name = spec["out_name"]
    insert_blanks = spec.get("insert_blanks", True)
    preserve = spec.get("preserve_substr", [])
    out_dir = os.path.join(sessions_dir, out_name)
    os.makedirs(out_dir, exist_ok=True)

    patterns = doc.objects_of_type("AudioPattern")
    scenes = doc.objects_of_type("Scene")

    def is_preserved(name: str) -> bool:
        return any(s in (name or "") for s in preserve)

    fixed_names = {it["name"] for it in spec["items"] if it["kind"] == "fixed"}
    fixed_scene = {}
    for s in scenes:
        nm = s.get_str("Object::DisplayName") or ""
        if nm in fixed_names and nm not in fixed_scene:
            fixed_scene[nm] = s

    # never swap a pattern that a fixed scene plays (would corrupt Bible/けんきん)
    def scene_pid(s: Obj) -> Optional[int]:
        d = _slot_tuple_map(s.field, slot)
        if d and 5 in d and d[5].varint != FF:
            return d[5].varint
        return None
    fixed_pids = {scene_pid(s) for s in fixed_scene.values()} - {None}

    spare_pids = sorted(int(p.get_num("Pattern::PatternID")) for p in patterns
                        if not is_preserved(p.get_str("Object::DisplayName"))
                        and int(p.get_num("Pattern::PatternID")) not in fixed_pids)

    # park all non-fixed existing scenes at the back, blanked
    for i, s in enumerate(scenes):
        if (s.get_str("Object::DisplayName") or "") in fixed_names:
            continue
        s.set_num("Object::Order", PARK_ORDER_BASE + i)
        _blank_existing_scene(s, slot)

    order = 0
    arrangement: List[Dict] = []
    skipped: List[Dict] = []
    errors: List[str] = []
    prev_kind = None

    for item in spec["items"]:
        kind = item["kind"]
        if insert_blanks and prev_kind is not None and not (prev_kind == "fixed" and kind == "fixed"):
            gen.add_blank(order=order)
            arrangement.append({"order": order, "name": "—", "kind": "blank"})
            order += 1

        if kind == "fixed":
            s = fixed_scene.get(item["name"])
            if not s:
                errors.append(f"fixed scene not found: {item['name']}")
            else:
                s.set_num("Object::Order", order)
                arrangement.append({"order": order, "name": item["name"], "kind": "fixed"})
                order += 1
        elif kind == "song":
            folder = item["folder"]
            if not os.path.isabs(folder):
                folder = os.path.join(sessions_dir, folder)
            ok, skip = list_clips(folder)
            skipped += [{"song": item.get("label", ""), "file": c.filename, "note": c.note}
                        for (c, _f, _fr) in skip]
            chosen = item.get("clips")  # optional filename allow-list
            chosen_set = {_nfc(x) for x in chosen} if chosen is not None else None
            for clip, full, frames in ok:
                if chosen_set is not None and _nfc(clip.filename) not in chosen_set:
                    continue
                if not spare_pids:
                    errors.append("ran out of reusable pattern slots")
                    break
                pid = spare_pids.pop(0)
                rel = posix_rel(full, out_dir)
                gen.swap_pattern(pid, clip, rel, frames)
                name = short_name(clip.section)
                gen.add_scene(pid, clip.measures, name, order=order)
                arrangement.append({"order": order, "name": name, "kind": "clip",
                                     "pid": pid, "bars": clip.measures, "bpm": clip.bpm,
                                     "file": clip.filename})
                order += 1
        prev_kind = kind

    path = save_session(doc, sessions_dir, out_name)
    return {
        "path": path,
        "arrangement": arrangement,
        "skipped": skipped,
        "errors": errors,
        "patterns": len(doc.objects_of_type("AudioPattern")),
        "scenes": len(doc.objects_of_type("Scene")),
    }
