"""Pytest fixtures for test_driver-driven host UI tests."""

from __future__ import annotations

from pathlib import Path
from typing import Iterator

import pytest

from client_for_test_driver import (
    UiDriver,
    ensure_test_driver_built,
    host_root_from_here,
)


@pytest.fixture(scope="session")
def host_dir() -> Path:
    return host_root_from_here()


@pytest.fixture(scope="session")
def test_driver_bin(host_dir: Path) -> Path:
    return ensure_test_driver_built(host_dir)


@pytest.fixture
def test_driver(
    host_dir: Path, test_driver_bin: Path, tmp_path: Path
) -> Iterator[UiDriver]:
    out = tmp_path / "out"
    with UiDriver(test_driver_bin, cwd=host_dir, out_dir=out, scale=1) as ui:
        yield ui
