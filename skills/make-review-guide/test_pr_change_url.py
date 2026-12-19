#!/usr/bin/env python3
"""Unit tests for pr_change_url (hash, range parse, URL shape)."""

from __future__ import annotations

import unittest
from pathlib import Path
from unittest.mock import patch

import pr_change_url as u


class HashAndUrlTests(unittest.TestCase):
    def test_viewport_path_hash_matches_github_diff_id(self) -> None:
        digest: str = u.path_sha256("spinme/shapes/viewport.py")
        self.assertEqual(
            digest,
            "44203d7c24dc03b51e0ecb1771d509578467d586b02d2aa94c367e79a132bf13",
        )

    def test_changes_url_single_line(self) -> None:
        url: str = u.changes_url(
            "jovlinger",
            "utils",
            14,
            "spinme/shapes/viewport.py",
            78,
            78,
            "R",
        )
        self.assertEqual(
            url,
            "https://github.com/jovlinger/utils/pull/14/changes"
            "#diff-44203d7c24dc03b51e0ecb1771d509578467d586b02d2aa94c367e79a132bf13R78",
        )

    def test_changes_url_range(self) -> None:
        url: str = u.changes_url(
            "jovlinger",
            "utils",
            14,
            "spinme/shapes/viewport.py",
            58,
            90,
            "R",
        )
        self.assertTrue(url.endswith("R58-R90"))

    def test_blob_url_range(self) -> None:
        url: str = u.blob_url(
            "jovlinger",
            "utils",
            "8fe36f173402482201945a1cfb82e743a9f15d9e",
            "spinme/host/shape/ta_draw_glass.h",
            1,
            10,
        )
        self.assertEqual(
            url,
            "https://github.com/jovlinger/utils/blob/"
            "8fe36f173402482201945a1cfb82e743a9f15d9e/"
            "spinme/host/shape/ta_draw_glass.h#L1-L10",
        )

    def test_parse_range_token(self) -> None:
        path, start, end = u.parse_range_token("spinme/shapes/viewport.py:58-90")
        self.assertEqual(path, "spinme/shapes/viewport.py")
        self.assertEqual(start, 58)
        self.assertEqual(end, 90)

    def test_normalize_range_rejects_past_eof(self) -> None:
        with self.assertRaises(u.UrlError):
            u.normalize_range(1, 10, 5)

    def test_lookup_session_blob_when_path_not_in_pr(self) -> None:
        session = u.LookupSession.__new__(u.LookupSession)
        session.root = Path("/repo")
        session.pr = 14
        session.owner = "jovlinger"
        session.repo = "utils"
        session.found = (14, "abc123", ["spinme/shapes/viewport.py"])
        session.sha = "abc123"
        local = Path("/repo/spinme/host/shape/ta_draw_glass.h")
        with patch.object(u, "resolve_local_path", return_value=local), patch.object(
            u, "repo_relpath", return_value="spinme/host/shape/ta_draw_glass.h"
        ), patch.object(u, "file_line_count", return_value=20):
            url, kind = session.lookup(
                "spinme/host/shape/ta_draw_glass.h", 1, 10
            )
        self.assertEqual(kind, "blob")
        self.assertEqual(
            url,
            "https://github.com/jovlinger/utils/blob/abc123/"
            "spinme/host/shape/ta_draw_glass.h#L1-L10",
        )


if __name__ == "__main__":
    unittest.main()
