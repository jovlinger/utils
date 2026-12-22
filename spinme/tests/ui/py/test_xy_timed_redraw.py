"""Timed product-glass frames: album 0..9 + title a..j vs xy_timed goldens.

Python owns asserts. C test_driver owns install/paint/snap.
"""

from __future__ import annotations

import os
import shutil
from pathlib import Path

from client_for_test_driver import UiDriver, files_bit_identical


TIMES = 10


def test_xy_timed_redraw_goldens(host_dir: Path, test_driver_bin: Path) -> None:
    actual_dir = host_dir / "build" / "xy_timed"
    golden_dir = host_dir.parent / "screenshots" / "xy_timed"
    regen = os.environ.get("REGEN_XY_TIMED") is not None
    actual_dir.mkdir(parents=True, exist_ok=True)
    golden_dir.mkdir(parents=True, exist_ok=True)

    paths: list[Path] = []
    with UiDriver(
        test_driver_bin, cwd=host_dir, out_dir=actual_dir, scale=1
    ) as ui:
        ui.set_text("ZONE", "4")
        ui.set_text("ARTIST", "k")
        ui.set_text("ALBUM", "0")
        ui.set_text("TITLE", "a")
        ui.status(42, 42, 1, 1)

        for t in range(TIMES):
            ui.set_text("ALBUM", str(t))
            ui.set_text("TITLE", chr(ord("a") + t))
            ui.status(42, 42, 1, 1)
            ui.clear()
            ui.paint()
            path = ui.snap(f"t{t:02d}.png")
            paths.append(path)
            golden = golden_dir / f"t{t:02d}.png"
            if regen:
                shutil.copyfile(path, golden)
            else:
                assert files_bit_identical(
                    path, golden
                ), f"PNG not bit-identical: {path} vs {golden}"

    assert paths[0].read_bytes() != paths[-1].read_bytes()
