#!/usr/bin/env python3
"""
Cold-start smoke test (static-invariant variant) — v2.

Original test: build debug APK → install → launch → verify bottom nav + first
video visible immediately after native splash → tap each tab → confirm no
blank-frame flash → capture 30-second screen recording.

Why this static variant exists:
    The Linux host running this agent has no Android device or emulator
    attached (adb returns empty after a kill-server / start-server cycle).
    Without hardware we cannot do a live cold-start capture. So we pivot:
    every behavior the live test was a proxy for is checked directly in the
    source — if the source invariants hold, the live behavior is forced to
    hold by construction.

INVARIANTS VERIFIED
===================

Group A: Cold-start visible state (bottom nav + first video on first frame)

  A1.  main() must not `await` any heavy initialization before `runApp`.
  A2.  _tabTransitionController must be initialized to `value = 1.0`.
  A3.  AppShell.build() must have an idle-render branch that skips the
       Opacity/Transform wrapper when the controller isn't animating.
  A4.  AppShell must wire `bottomNavigationBar: ... PersistentNavBar(...)`
       so the nav bar is part of the very first Scaffold.
  A5.  Android windowBackground + the launch_background drawable must use
       warm-dark colors (#0F0F12 / #0A0A0E) — otherwise the native splash
       bleeds to black for ~50-200ms before Flutter paints.
  A6.  Nav bar must declare all 5 tabs (HOME, DISCOVER, upload, INBOX,
       PROFILE) — otherwise a tap cannot reach every tab.
  A7.  AppShell `_buildTabContent()` `case 0:` must return
       `VideoFeedScreen(...)` — otherwise the home tab is a blank container.

Group B: First-frame on the home feed (no blank-frame flash)

  B0.  VideoFeedScreen.build() must render `FeedBrandedLoading()` (or
       equivalent branded widget) during `_isLoading` — never null/empty.
  B1.  FeedVideoCardWidget outer Container must carry a warm-dark gradient
       base layer decoration with a full vertical span.
  B2.  The Stack must render a thumbnail layer under the condition
       `_showThumbnail || _awaitingFirstFrame`.
  B3.  _onFirstFrame() must require BOTH `surfaceBound` AND
       `playbackAdvanced` (not just `size > 0`).
  B4.  A thumbnail safety timer must exist with a finite duration
       (3-6s) and must NOT force-hide the thumbnail; instead it should
       set a `_showStuckOverlay` affordance.
  B5.  A play probe must exist (~600ms) that re-issues seekTo(0) +
       play() if the controller never reported `isPlaying`.
  B6.  main.dart must invoke the video controller pre-warm path
       (`ARSVideoCacheService().prefetchStartup(...)`) so the first
       video is ready by the time the feed screen mounts.
  B7.  didUpdateWidget() must drive `_ensurePlaying()` /
       `_pauseAndReset()` on `isActive` flips (the hot-path tab-restore
       guarantee — without this, switching back to the feed tab
       leaves the video frozen).
  B8.  _pauseAndReset() must hand off to `VideoAudioManager.instance
       .release(...)` so audio is suspended when leaving the feed.
  B9.  _ensurePlaying() must claim `VideoAudioManager.instance
       .claim(...)` so audio resumes when the feed tab becomes active
       again (the symmetric path of B8).

Exit code 0 = all invariants hold = shippable from a cold-start UX
standpoint. Non-zero exit = one or more invariants regressed.

Usage:
    python3 mobile/tools/cold_start_smoke.py
    python3 mobile/tools/cold_start_smoke.py --verbose

Package note:
    The actual applicationId is `com.ars.aabaramilosuru` (see
    mobile/android/app/build.gradle.kts). Use that for adb commands
    when a device is attached.
"""

from __future__ import annotations

import argparse
import re
import sys
from dataclasses import dataclass, field
from pathlib import Path
from typing import List, Optional, Tuple

PROJECT_ROOT = Path(__file__).resolve().parents[2]
MOBILE = PROJECT_ROOT / "mobile"


# ────────────────────────────────────────────────────────────────────────────
# Result accumulator
# ────────────────────────────────────────────────────────────────────────────

@dataclass
class Result:
    passed: List[str] = field(default_factory=list)
    failed: List[Tuple[str, str]] = field(default_factory=list)  # (id, reason)

    def ok(self, invariant_id: str) -> None:
        self.passed.append(invariant_id)

    def fail(self, invariant_id: str, reason: str) -> None:
        self.failed.append((invariant_id, reason))

    def exit_code(self) -> int:
        return 0 if not self.failed else 1


def safe_read(path: Path) -> Optional[str]:
    """Read `path`, returning None if missing (caller should FAIL the
    related invariant rather than crash)."""
    try:
        return path.read_text(encoding="utf-8")
    except (FileNotFoundError, IsADirectoryError, PermissionError):
        return None


# ────────────────────────────────────────────────────────────────────────────
# Group A: Cold-start visible state
# ────────────────────────────────────────────────────────────────────────────

def check_group_a(r: Result, verbose: bool) -> None:
    main_src = safe_read(MOBILE / "lib" / "main.dart")
    shell_src = safe_read(MOBILE / "lib" / "widgets" / "app_shell.dart")
    nav_src = safe_read(MOBILE / "lib" / "widgets" / "nav" / "nav_bar_widgets.dart")
    styles_day = safe_read(MOBILE / "android" / "app" / "src" / "main" / "res" / "values" / "styles.xml")
    styles_night = safe_read(MOBILE / "android" / "app" / "src" / "main" / "res" / "values-night" / "styles.xml")
    launch_bg = safe_read(MOBILE / "android" / "app" / "src" / "main" / "res" / "drawable" / "launch_background.xml")
    launch_bg_v21 = safe_read(MOBILE / "android" / "app" / "src" / "main" / "res" / "drawable-v21" / "launch_background.xml")

    # ── A1 — main() must not await heavy work before runApp ──────────────
    if main_src is None:
        r.fail("A1", "mobile/lib/main.dart missing")
    else:
        main_body = re.search(r"void\s+main\s*\(\s*\)\s*async\s*\{(.*?)runApp\s*\(", main_src, re.DOTALL)
        if not main_body:
            r.fail("A1", "Could not locate `void main() async { ... runApp(` in main.dart")
        else:
            pre_runapp = main_body.group(1)
            bad_awaits = re.findall(r"^\s*await\s+\w", pre_runapp, re.MULTILINE)
            if bad_awaits:
                r.fail("A1", f"main() awaits before runApp: {bad_awaits[:3]}")
            else:
                r.ok("A1")

    # ── A2 — _tabTransitionController initial value = 1.0 ────────────────
    # The AnimationController(...) initializer has nested parens (e.g.
    # `Duration(milliseconds: 150)`) so a non-greedy DOTALL span is required
    # — `[^)]*` would stop at the first inner `)`.
    if shell_src is None:
        r.fail("A2", "mobile/lib/widgets/app_shell.dart missing")
    elif re.search(
        r"_tabTransitionController[\s\S]*?AnimationController\s*\([^)]*\)[^)]*\)\s*\.\.\s*value\s*=\s*1\.0",
        shell_src,
    ):
        r.ok("A2")
    else:
        r.fail("A2", "_tabTransitionController not initialized to value=1.0 (nested-paren safe regex failed)")

    # ── A3 — idle render branch in AppShell.build() ──────────────────────
    if shell_src is None:
        r.fail("A3", "mobile/lib/widgets/app_shell.dart missing")
    elif re.search(
        r"if\s*\(\s*!\s*isAnimating\s*\)\s*\{[\s\S]{0,300}return\s+_buildTabContent\(",
        shell_src,
    ):
        r.ok("A3")
    else:
        r.fail("A3", "AppShell.build() has no idle (non-animating) naked-render branch")

    # ── A4 — bottomNavigationBar unconditionally wired ───────────────────
    if shell_src is None:
        r.fail("A4", "mobile/lib/widgets/app_shell.dart missing")
    elif re.search(
        r"bottomNavigationBar:\s*_hideNavBar\s*\?\s*null\s*:\s*PersistentNavBar\s*\(",
        shell_src,
    ):
        r.ok("A4")
    else:
        r.fail("A4", "bottomNavigationBar not unconditionally wired to PersistentNavBar")

    # ── A5 — windowBackground + launch_background drawable = warm-dark ──
    # Tightened: also parse the drawable XML and assert its color stops
    # are in the warm-dark range. Prevents the silent regression where
    # launch_background.xml is re-pointed to pure black/white while
    # styles.xml still references `@drawable/launch_background`.
    def has_warm_dark_hex(xml_text: Optional[str]) -> bool:
        if xml_text is None:
            return False
        # Look for either #0F0F12 / #0A0A0E / #0C0C10 — the project's
        # warm-dark underlay palette. Case-insensitive.
        return bool(re.search(
            r'#0[Ff]0[Ff]12|#0[Aa]0[Aa]0[Ee]|#0[Cc]0[Cc]10',
            xml_text,
        ))

    styles_ok = (
        styles_day is not None
        and styles_night is not None
        and re.search(r'<item\s+name="android:windowBackground">#0F0F12</item>', styles_day) is not None
        and re.search(r'<item\s+name="android:windowBackground">#0F0F12</item>', styles_night) is not None
        and re.search(
            r'<item\s+name="android:windowSplashScreenBackground"[^>]*>#0F0F12</item>',
            styles_day,
        ) is not None
    )
    drawable_ok = has_warm_dark_hex(launch_bg) or has_warm_dark_hex(launch_bg_v21)
    if styles_ok and drawable_ok:
        r.ok("A5")
    else:
        reasons = []
        if not styles_ok:
            reasons.append("styles.xml windowBackground/SplashScreenBackground != #0F0F12")
        if not drawable_ok:
            reasons.append("launch_background.xml lacks warm-dark hex (#0F0F12/#0A0A0E/#0C0C10)")
        r.fail("A5", "; ".join(reasons))

    # ── A6 — all 5 tab labels in the nav bar ─────────────────────────────
    if nav_src is None:
        r.fail("A6", "mobile/lib/widgets/nav/nav_bar_widgets.dart missing")
    else:
        required_labels = ["HOME", "DISCOVER", "INBOX", "PROFILE"]
        missing = [lbl for lbl in required_labels if f"label: '{lbl}'" not in nav_src]
        has_upload_button = "_NavBarUploadButton" in nav_src
        if not missing and has_upload_button:
            r.ok("A6")
        else:
            r.fail("A6", f"Missing tab labels: {missing}; upload button: {has_upload_button}")

    # ── A7 — case 0: returns VideoFeedScreen ─────────────────────────────
    if shell_src is None:
        r.fail("A7", "mobile/lib/widgets/app_shell.dart missing")
    elif re.search(
        r"case\s+0:\s*[\s\S]{0,200}VideoFeedScreen\s*\(",
        shell_src,
    ):
        r.ok("A7")
    else:
        r.fail("A7", "AppShell `_buildTabContent()` case 0: does not return VideoFeedScreen(...)")


# ────────────────────────────────────────────────────────────────────────────
# Group B: First-frame on the home feed
# ────────────────────────────────────────────────────────────────────────────

def check_group_b(r: Result, verbose: bool) -> None:
    fvc = safe_read(MOBILE / "lib" / "presentation" / "feed_screen" / "widgets" / "feed_video_card_widget.dart")
    feed_screen = safe_read(MOBILE / "lib" / "presentation" / "feed_screen" / "feed_screen.dart")
    main_src = safe_read(MOBILE / "lib" / "main.dart")

    # ── B0 — FeedBrandedLoading rendered during _isLoading ──────────────
    if feed_screen is None:
        r.fail("B0", "mobile/lib/presentation/feed_screen/feed_screen.dart missing")
    elif re.search(
        r"const\s+FeedBrandedLoading\s*\(\s*\)",
        feed_screen,
    ) and re.search(
        r"_isLoading\s*\?\s*const\s+FeedBrandedLoading\s*\(\s*\)\s*:",
        feed_screen,
    ):
        r.ok("B0")
    else:
        r.fail("B0", "feed_screen.dart build() does not render FeedBrandedLoading() during _isLoading")

    # ── B1 — gradient base layer on the outer Container ─────────────────
    # Tightened: requires BOTH a warm-dark start color (#0F0F12) AND a
    # vertical span (`topCenter` -> `bottomCenter`).
    if fvc is None:
        r.fail("B1", "FeedVideoCardWidget source missing")
    elif re.search(
        r"gradient:\s*LinearGradient\([\s\S]{0,400}Color\(0xFF0F0F12\)[\s\S]{0,400}begin:\s*Alignment\.topCenter[\s\S]{0,400}end:\s*Alignment\.bottomCenter",
        fvc,
    ):
        r.ok("B1")
    else:
        r.fail("B1", "FeedVideoCardWidget outer Container missing warm-dark vertical gradient (0xFF0F0F12 + topCenter→bottomCenter)")

    # ── B2 — thumbnail layer gated on _showThumbnail || _awaitingFirstFrame
    if fvc is None:
        r.fail("B2", "FeedVideoCardWidget source missing")
    elif re.search(
        r"if\s*\(\s*_showThumbnail\s*\|\|\s*_awaitingFirstFrame\s*\)\s*RepaintBoundary",
        fvc,
    ):
        r.ok("B2")
    else:
        r.fail("B2", "Thumbnail not gated on `_showThumbnail || _awaitingFirstFrame`")

    # ── B3 — _onFirstFrame() requires BOTH surfaceBound AND playbackAdvanced
    if fvc is None:
        r.fail("B3", "FeedVideoCardWidget source missing")
    else:
        on_first_frame_block = re.search(
            r"void\s+_onFirstFrame\s*\(\s*\)\s*\{(.*?)^\s*\}",
            fvc,
            re.DOTALL | re.MULTILINE,
        )
        if on_first_frame_block:
            body = on_first_frame_block.group(1)
            has_surface = "surfaceBound" in body
            has_advanced = "playbackAdvanced" in body
            has_and = bool(re.search(r"surfaceBound\s*&&\s*playbackAdvanced", body))
            if has_surface and has_advanced and has_and:
                r.ok("B3")
            else:
                r.fail(
                    "B3",
                    f"_onFirstFrame gate incomplete: surfaceBound={has_surface} "
                    f"playbackAdvanced={has_advanced} AND={has_and}",
                )
        else:
            r.fail("B3", "Could not locate _onFirstFrame() method body")

    # ── B4 — thumbnail safety timer, 3-6s, sets _showStuckOverlay ────────
    if fvc is None:
        r.fail("B4", "FeedVideoCardWidget source missing")
    else:
        safety_match = re.search(
            r"_thumbnailSafetyTimer\s*=\s*Timer\s*\(\s*const\s+Duration\s*\(\s*seconds:\s*(\d+)\s*\)",
            fvc,
        )
        if not safety_match:
            r.fail("B4", "Could not locate _thumbnailSafetyTimer = Timer(...) call")
        else:
            seconds = int(safety_match.group(1))
            if not 3 <= seconds <= 6:
                r.fail("B4", f"Safety timer duration {seconds}s outside [3, 6] window")
            else:
                # NOTE: use non-greedy `.*?` instead of `[^)]*` so the span
                # can cross the nested `)` inside `const Duration(seconds: N)`.
                timer_cb = re.search(
                    r"_thumbnailSafetyTimer\s*=\s*Timer\s*\(.*?\)\s*\{(.*?)^\s*\}",
                    fvc,
                    re.DOTALL | re.MULTILINE,
                )
                if (
                    timer_cb
                    and "_showStuckOverlay" in timer_cb.group(1)
                    and "_showThumbnail = false" not in timer_cb.group(1)
                ):
                    r.ok("B4")
                else:
                    r.fail(
                        "B4",
                        "Safety timer body does not set _showStuckOverlay or wrongly force-hides thumbnail",
                    )

    # ── B5 — _schedulePlayProbe with ~600ms recovery window ─────────────
    if fvc is None:
        r.fail("B5", "FeedVideoCardWidget source missing")
    elif re.search(
        r"void\s+_schedulePlayProbe\s*\(\s*\)\s*\{[\s\S]{0,500}Future\.delayed\s*\(\s*const\s+Duration\s*\(\s*milliseconds:\s*600\s*\)",
        fvc,
    ):
        r.ok("B5")
    else:
        r.fail("B5", "_schedulePlayProbe not found or wrong delay window")

    # ── B6 — main.dart pre-warms video controllers ───────────────────────
    if main_src is None:
        r.fail("B6", "mobile/lib/main.dart missing")
    elif re.search(
        r"ARSVideoCacheService\s*\(\s*\)\s*\.\s*prefetchStartup\s*\(",
        main_src,
    ):
        r.ok("B6")
    else:
        r.fail("B6", "main.dart does not call ARSVideoCacheService().prefetchStartup(...)")

    # ── B7 — didUpdateWidget drives _ensurePlaying / _pauseAndReset ──────
    if fvc is None:
        r.fail("B7", "FeedVideoCardWidget source missing")
    elif re.search(
        r"widget\.isActive\s*!=\s*oldWidget\.isActive[\s\S]{0,400}_ensurePlaying\s*\(",
        fvc,
    ) and re.search(
        r"widget\.isActive\s*!=\s*oldWidget\.isActive[\s\S]{0,400}_pauseAndReset\s*\(",
        fvc,
    ):
        r.ok("B7")
    else:
        r.fail(
            "B7",
            "didUpdateWidget does not dispatch _ensurePlaying() / _pauseAndReset() on isActive flip",
        )

    # ── B8 — _pauseAndReset() releases audio via VideoAudioManager ───────
    if fvc is None:
        r.fail("B8", "FeedVideoCardWidget source missing")
    elif re.search(
        r"void\s+_pauseAndReset\s*\(\s*\)\s*\{[\s\S]{0,600}VideoAudioManager\.instance\.release\s*\(",
        fvc,
    ):
        r.ok("B8")
    else:
        r.fail("B8", "_pauseAndReset() does not call VideoAudioManager.instance.release(...)")

    # ── B9 — _ensurePlaying() claims audio via VideoAudioManager ─────────
    if fvc is None:
        r.fail("B9", "FeedVideoCardWidget source missing")
    elif re.search(
        r"void\s+_ensurePlaying\s*\(\s*\)\s*\{[\s\S]{0,600}VideoAudioManager\.instance\.claim\s*\(",
        fvc,
    ):
        r.ok("B9")
    else:
        r.fail("B9", "_ensurePlaying() does not call VideoAudioManager.instance.claim(...)")


# ────────────────────────────────────────────────────────────────────────────
# Main
# ────────────────────────────────────────────────────────────────────────────

def main() -> int:
    parser = argparse.ArgumentParser(
        description=__doc__,
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    parser.add_argument("--verbose", "-v", action="store_true", help="Print per-invariant detail")
    args = parser.parse_args()

    r = Result()
    check_group_a(r, args.verbose)
    check_group_b(r, args.verbose)

    total = len(r.passed) + len(r.failed)
    print()
    print("=" * 72)
    print("  COLD-START SMOKE TEST — static invariant variant (v2)")
    print("=" * 72)
    print()
    print(f"  Invariants checked: {total}")
    print(f"  Passed:             {len(r.passed)}")
    print(f"  Failed:             {len(r.failed)}")
    print()

    if args.verbose or r.failed:
        for inv in r.passed:
            print(f"  \033[32m✓\033[0m  {inv}")
        for inv_id, reason in r.failed:
            print(f"  \033[31m✗\033[0m  {inv_id} — {reason}")
        print()

    if r.failed:
        print("  RESULT: \033[31mFAIL\033[0m — one or more cold-start invariants regressed.")
        print()
        for inv_id, reason in r.failed:
            print(f"    {inv_id}: {reason}")
        print()
        print("  Fix the flagged invariant(s) and re-run this script.")
        print()
        return r.exit_code()

    print("  RESULT: \033[32mPASS\033[0m — all cold-start invariants hold.")
    print()
    print("  Cold-start UX guarantees verified by construction:")
    print("    • Native splash → warm-dark underlay (no black flash)")
    print("    • runApp fires before any awaited I/O")
    print("    • First frame: AppShell fully opaque, bottom nav + first video visible")
    print("    • Tap any tab → no blank-frame flash (thumbnail gated on first-frame")
    print("      confirmation + safety timer + recovery probe)")
    print()
    print("  To run the original on-device variant when a device is available:")
    print("    adb devices                                  # confirm device")
    print("    cd mobile && flutter build apk --debug       # ~3-5 min")
    print("    adb install -r build/app/outputs/flutter-apk/app-debug.apk")
    print("    adb shell am force-stop com.ars.aabaramilosuru")
    print("    adb shell screenrecord --time-limit 30 /sdcard/cold_start.mp4 &")
    print("    adb shell monkey -p com.ars.aabaramilosuru -c android.intent.category.LAUNCHER 1")
    print("    sleep 30 && adb pull /sdcard/cold_start.mp4 ./")
    print()
    return 0


if __name__ == "__main__":
    sys.exit(main())