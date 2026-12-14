"""Product-glass compose demo: title Recolor OUTSIDE/INSIDE + clock-driven ox.

Python owns asserts (nest, strong channel, frame diffs). C test_driver paints.
Title Viewport.ox is recalculated from injected clock ms on each update.
"""

from __future__ import annotations

from pathlib import Path

from client_for_test_driver import UiDriver

FRAMES = 24
NEST_SWITCH = 12
WORD_PERIOD = 4
ICON_PERIOD = 3
# KV default title_scroll_ms: ox ticks once per SCROLL_MS.
SCROLL_MS = 40
TITLE = "A Very Long Track Title That Must Scroll Across The Glass"
WORDS = ("one", "two", "three")

NEST_OUTSIDE = 1
NEST_INSIDE = 2


def test_compose_timed_nests(host_dir: Path, test_driver_bin: Path) -> None:
    actual_dir = host_dir / "build" / "compose_timed"
    actual_dir.mkdir(parents=True, exist_ok=True)

    snap0: bytes | None = None
    snap_nest: bytes | None = None
    last: bytes | None = None

    with UiDriver(
        test_driver_bin, cwd=host_dir, out_dir=actual_dir, scale=1
    ) as ui:
        ui.set_text("ZONE", "spinme")
        ui.set_text("ARTIST", "The Cure")
        ui.set_text("ALBUM", "one")
        ui.set_text("TITLE", TITLE)
        ui.status(42, 42, 0, 0)

        for t in range(FRAMES):
            word_i = (t // WORD_PERIOD) % 3
            play = 0 if ((t // ICON_PERIOD) % 2) == 0 else 1
            if t < NEST_SWITCH:
                ui.recolor("OUTSIDE", 0x3F, 0x3F, 0x3F, 0x3F, 0, 0)
            else:
                ui.recolor("INSIDE", 0x3F, 0x3F, 0x3F, 0, 0, 0x3F)
            ui.set_text("ALBUM", WORDS[word_i])
            ui.status(42, 42, play, play)
            ui.clock(t * SCROLL_MS)
            ui.update()
            ui.clear()
            ui.paint()
            path = ui.snap(f"t{t:02d}.png")
            data = path.read_bytes()
            last = data
            if t == 0:
                snap0 = data
                assert ui.probe_red() is True
                assert ui.nest() == NEST_OUTSIDE
            if t == NEST_SWITCH:
                snap_nest = data
                assert ui.probe_blue() is True
                assert ui.nest() == NEST_INSIDE

    assert snap0 is not None and snap_nest is not None and last is not None
    assert snap0 != last
    assert snap0 != snap_nest
