"""Drive host/build/test_driver: stdin commands, stdout PNG paths."""

from __future__ import annotations

import select
import subprocess
import time
from pathlib import Path
from typing import List, Optional, TextIO


class UiDriverError(RuntimeError):
    """test_driver reported ERR or exited unexpectedly."""


class UiDriver:
    """Subprocess wrapper for the host-only product glass test REPL."""

    def __init__(
        self,
        binary: Path,
        *,
        cwd: Path,
        out_dir: Path,
        fw: Optional[Path] = None,
        scale: int = 1,
        artwork: Optional[Path] = None,
    ) -> None:
        self._binary: Path = binary
        self._cwd: Path = cwd
        self._out_dir: Path = out_dir
        self._fw: Optional[Path] = fw
        self._scale: int = scale
        self._artwork: Optional[Path] = artwork
        self._proc: Optional[subprocess.Popen[str]] = None
        self._stderr_buf: List[str] = []

    def __enter__(self) -> "UiDriver":
        self.start()
        return self

    def __exit__(self, exc_type: object, exc: object, tb: object) -> None:
        self.close()

    def start(self) -> None:
        if self._proc is not None:
            raise UiDriverError("already started")
        self._out_dir.mkdir(parents=True, exist_ok=True)
        cmd: List[str] = [
            str(self._binary),
            "--out",
            str(self._out_dir),
            "--scale",
            str(self._scale),
        ]
        if self._fw is not None:
            cmd.extend(["--fw", str(self._fw)])
        if self._artwork is not None:
            cmd.extend(["--artwork", str(self._artwork)])
        self._proc = subprocess.Popen(
            cmd,
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
            cwd=str(self._cwd),
            bufsize=1,
        )
        self._wait_stderr_prefix("OK ready", timeout_s=60.0)

    def close(self) -> None:
        if self._proc is None:
            return
        try:
            if self._proc.poll() is None:
                try:
                    self._write("quit")
                    self._proc.wait(timeout=5)
                except (UiDriverError, subprocess.TimeoutExpired, BrokenPipeError):
                    self._proc.kill()
                    self._proc.wait(timeout=5)
        finally:
            self._proc = None

    def set_text(self, field: str, text: str) -> None:
        self._cmd(f"set {field} {text}")

    def status(
        self, vol: int, desired: int, playing: int, polled: int
    ) -> None:
        self._cmd(f"status {vol} {desired} {playing} {polled}")

    def recolor_off(self) -> None:
        self._cmd("recolor OFF")

    def recolor(
        self,
        nest: str,
        fr: int,
        fg: int,
        fb: int,
        tr: int,
        tg: int,
        tb: int,
    ) -> None:
        self._cmd(f"recolor {nest} {fr} {fg} {fb} {tr} {tg} {tb}")

    def clear(self) -> None:
        self._cmd("clear")

    def paint(self) -> None:
        self._cmd("paint", ok_prefix="OK paint")

    def clock(self, ms: int) -> None:
        """Inject millis (epoch or test origin). Viewport.ox is f(ms) on update."""
        self._cmd(f"clock {ms}", ok_prefix="OK clock")

    def update(self) -> tuple[bool, bool]:
        """Run ta_glass_update; return (did_title, did_clock) dirty flags."""
        line = self._cmd("update", ok_prefix="OK update")
        # OK update title=0|1 clock=0|1
        title = False
        clock = False
        for part in line.split():
            if part.startswith("title="):
                title = part.split("=", 1)[1] == "1"
            elif part.startswith("clock="):
                clock = part.split("=", 1)[1] == "1"
        return title, clock

    def snap(self, rel_or_abs: str) -> Path:
        """Run snap; return absolute path printed on stdout."""
        self._write(f"snap {rel_or_abs}")
        path_line = self._read_line(self._stdout(), timeout_s=30.0)
        self._wait_stderr_prefix("OK snap", timeout_s=5.0)
        path = Path(path_line)
        if not path.is_file():
            raise UiDriverError(f"snap path missing: {path}")
        return path

    def probe_red(self) -> bool:
        return self._result_strong("probe-red")

    def probe_blue(self) -> bool:
        return self._result_strong("probe-blue")

    def nest(self) -> int:
        self._write("nest")
        line = self._wait_stderr_prefix("RESULT nest=", timeout_s=5.0)
        return int(line.split("=", 1)[1].strip())

    def _result_strong(self, cmd: str) -> bool:
        self._write(cmd)
        line = self._wait_stderr_prefix("RESULT strong=", timeout_s=5.0)
        return line.split("=", 1)[1].strip() == "1"

    def _cmd(self, line: str, ok_prefix: str = "OK ") -> str:
        self._write(line)
        return self._wait_stderr_prefix(ok_prefix, timeout_s=30.0)

    def _stdout(self) -> TextIO:
        assert self._proc is not None and self._proc.stdout is not None
        return self._proc.stdout

    def _stderr(self) -> TextIO:
        assert self._proc is not None and self._proc.stderr is not None
        return self._proc.stderr

    def _write(self, line: str) -> None:
        if self._proc is None or self._proc.stdin is None:
            raise UiDriverError("not started")
        if self._proc.poll() is not None:
            raise UiDriverError(
                f"test_driver exited early: {self._proc.returncode}"
            )
        self._proc.stdin.write(line + "\n")
        self._proc.stdin.flush()

    def _read_line(self, stream: TextIO, timeout_s: float) -> str:
        deadline = time.monotonic() + timeout_s
        while time.monotonic() < deadline:
            if self._proc is not None and self._proc.poll() is not None:
                raise UiDriverError(
                    f"test_driver exited ({self._proc.returncode}); "
                    f"stderr={''.join(self._stderr_buf[-20:])}"
                )
            ready, _, _ = select.select([stream], [], [], 0.05)
            if not ready:
                continue
            line = stream.readline()
            if line:
                return line.rstrip("\n\r")
        raise UiDriverError("timeout waiting for stream line")

    def _wait_stderr_prefix(self, prefix: str, timeout_s: float) -> str:
        deadline = time.monotonic() + timeout_s
        while time.monotonic() < deadline:
            remaining = max(0.01, deadline - time.monotonic())
            try:
                line = self._read_line(
                    self._stderr(), timeout_s=min(0.25, remaining)
                )
            except UiDriverError as exc:
                if "exited" in str(exc):
                    raise
                continue
            self._stderr_buf.append(line + "\n")
            if line.startswith("ERR"):
                raise UiDriverError(line)
            if line.startswith(prefix):
                return line
        raise UiDriverError(
            f"timeout waiting for {prefix!r}; "
            f"stderr={''.join(self._stderr_buf[-20:])}"
        )


def files_bit_identical(a: Path, b: Path) -> bool:
    if not a.is_file() or not b.is_file():
        return False
    if a.stat().st_size != b.stat().st_size:
        return False
    return a.read_bytes() == b.read_bytes()


def ensure_test_driver_built(host_dir: Path) -> Path:
    """Build test_driver via make if missing; return binary path."""
    binary = host_dir / "build" / "test_driver"
    subprocess.run(
        ["make", "build/test_driver"],
        cwd=str(host_dir),
        check=True,
    )
    if not binary.is_file():
        raise UiDriverError(f"missing {binary}")
    return binary


def host_root_from_here() -> Path:
    """spinme/host -- this file lives in tests/ui/py/."""
    return Path(__file__).resolve().parents[3] / "host"
