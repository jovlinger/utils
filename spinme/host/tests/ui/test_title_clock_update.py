"""Title Viewport.ox is f(clock ms); quiet update needs no repaint.

Same now_ms => same ox => did_title=0. Advance one scroll_ms tick => dirty.
"""

from __future__ import annotations

from pathlib import Path

from client_for_test_driver import UiDriver

SCROLL_MS = 40
TITLE = "A Very Long Track Title That Must Scroll Across The Glass"


def test_title_update_dirty_vs_quiet(
    host_dir: Path, test_driver_bin: Path
) -> None:
    out = host_dir / "build" / "title_clock_update"
    out.mkdir(parents=True, exist_ok=True)

    with UiDriver(test_driver_bin, cwd=host_dir, out_dir=out, scale=1) as ui:
        ui.set_text("ZONE", "spinme")
        ui.set_text("ARTIST", "The Cure")
        ui.set_text("ALBUM", "Disintegration")
        ui.set_text("TITLE", TITLE)
        ui.status(42, 42, 1, 1)

        ui.clock(SCROLL_MS)
        did_title, _ = ui.update()
        assert did_title is True  # ox = 1 tick from install 0

        did_title, did_clock = ui.update()
        assert did_title is False
        assert did_clock is False

        ui.clock(2 * SCROLL_MS)
        did_title, _ = ui.update()
        assert did_title is True

        ui.clock(2 * SCROLL_MS)
        did_title, did_clock = ui.update()
        assert did_title is False
        assert did_clock is False
