"""Result tests for apply_resilience.py.

These check the patched files on disk (what Volumio will actually load), not
how many times the applier touched them.
"""

import contextlib
import io
import os
import shutil
import tempfile
import unittest
from typing import Dict, List

import apply_resilience as ar


def _fixture_for(rel: str) -> str:
    """Build a fake upstream file that contains every old snippet for rel."""
    olds: List[str] = [old for r, old, _new in ar.PATCHES if r == rel]
    return "// upstream header\n" + "\n// ---\n".join(olds) + "\n// upstream footer\n"


class ApplyResilienceTest(unittest.TestCase):
    def setUp(self) -> None:
        self.root: str = tempfile.mkdtemp(prefix="volumio-resilience-test-")
        for rel in (ar.NETWORKFS_REL, ar.MPD_REL):
            path: str = os.path.join(self.root, rel)
            os.makedirs(os.path.dirname(path), exist_ok=True)
            with open(path, "w", encoding="utf-8") as fh:
                fh.write(_fixture_for(rel))

    def tearDown(self) -> None:
        shutil.rmtree(self.root, ignore_errors=True)

    def _read(self, rel: str) -> str:
        with open(os.path.join(self.root, rel), "r", encoding="utf-8") as fh:
            return fh.read()

    def test_patched_files_contain_new_text_and_not_old(self) -> None:
        ar.apply_all(self.root, ar.PATCHES)
        for rel in (ar.NETWORKFS_REL, ar.MPD_REL):
            text: str = self._read(rel)
            for prel, old, new in ar.PATCHES:
                if prel != rel:
                    continue
                self.assertIn(new, text, "new text missing for %s" % rel)
                self.assertNotIn(old, text, "old text survived in %s" % rel)

    def test_second_run_is_a_no_op(self) -> None:
        ar.apply_all(self.root, ar.PATCHES)
        before: Dict[str, str] = {
            rel: self._read(rel) for rel in (ar.NETWORKFS_REL, ar.MPD_REL)
        }
        written: List[str] = ar.apply_all(self.root, ar.PATCHES)
        self.assertEqual(written, [])
        for rel, text in before.items():
            self.assertEqual(self._read(rel), text)

    def test_backup_keeps_pre_patch_original(self) -> None:
        original: str = self._read(ar.MPD_REL)
        ar.apply_all(self.root, ar.PATCHES)
        ar.apply_all(self.root, ar.PATCHES)
        backup: str = os.path.join(self.root, ar.MPD_REL + ar.BACKUP_SUFFIX)
        with open(backup, "r", encoding="utf-8") as fh:
            self.assertEqual(fh.read(), original)

    def test_upstream_drift_fails_loudly(self) -> None:
        path: str = os.path.join(self.root, ar.MPD_REL)
        with open(path, "w", encoding="utf-8") as fh:
            fh.write("// some other upstream version with no rescan call\n")
        with self.assertRaises(ValueError):
            ar.apply_all(self.root, ar.PATCHES)

    def test_main_returns_nonzero_for_missing_root(self) -> None:
        missing: str = os.path.join(self.root, "does-not-exist")
        with contextlib.redirect_stderr(io.StringIO()) as err:
            status: int = ar.main(["apply_resilience.py", missing])
        self.assertEqual(status, 1)
        self.assertIn("FAIL", err.getvalue())


if __name__ == "__main__":
    unittest.main()
