#!/usr/bin/env python3
"""Unit tests for rewrite_review_guide (code: href rewrite)."""

from __future__ import annotations

import unittest
from typing import List, Optional, Tuple
from unittest.mock import Mock

import rewrite_review_guide as r


class FakeSession:
    """Stand-in LookupSession for rewrite tests."""

    def __init__(self) -> None:
        self.calls: List[Tuple[str, int, Optional[int], str]] = []

    def lookup(
        self,
        raw_path: str,
        start: int,
        end: Optional[int],
        side: str = "R",
    ) -> Tuple[str, str]:
        self.calls.append((raw_path, start, end, side))
        stop = start if end is None else end
        if raw_path.endswith("ta_draw_glass.h"):
            url = (
                "https://github.com/jovlinger/utils/blob/deadbeef/"
                f"{raw_path}#L{start}-L{stop}"
            )
            return url, "blob"
        digest = "44203d7c24dc03b51e0ecb1771d509578467d586b02d2aa94c367e79a132bf13"
        if start == stop:
            frag = f"{side}{start}"
        else:
            frag = f"{side}{start}-{side}{stop}"
        url = (
            "https://github.com/jovlinger/utils/pull/14/changes"
            f"#diff-{digest}{frag}"
        )
        return url, "pr-changes"


class ParseAndRewriteTests(unittest.TestCase):
    def test_parse_code_spec_range_and_side(self) -> None:
        path, start, end, side = r.parse_code_spec(
            "spinme/shapes/viewport.py:58-90:L"
        )
        self.assertEqual(path, "spinme/shapes/viewport.py")
        self.assertEqual(start, 58)
        self.assertEqual(end, 90)
        self.assertEqual(side, "L")

    def test_parse_code_spec_requires_line(self) -> None:
        with self.assertRaises(r.RewriteError):
            r.parse_code_spec("spinme/shapes/viewport.py")

    def test_rewrite_pr_and_blob_and_leave_file_links(self) -> None:
        html = (
            '<a href="#fc-1">in</a>\n'
            '<a href="code:spinme/shapes/viewport.py:78" target="code">v</a>\n'
            '<a href="code:spinme/host/shape/ta_draw_glass.h:1-10" '
            'target="code">ctx</a>\n'
            '<a href="file:///tmp/wip.py" target="code">wip</a>\n'
        )
        session = FakeSession()
        out = r.rewrite_html(html, pr=14, session=session)
        self.assertIn(
            "https://github.com/jovlinger/utils/pull/14/changes#"
            "diff-44203d7c24dc03b51e0ecb1771d509578467d586b02d2aa94c367e79a132bf13R78",
            out,
        )
        self.assertIn(
            "https://github.com/jovlinger/utils/blob/deadbeef/"
            "spinme/host/shape/ta_draw_glass.h#L1-L10",
            out,
        )
        self.assertIn('href="#fc-1"', out)
        self.assertIn('href="file:///tmp/wip.py"', out)
        self.assertNotIn("code:", out)
        self.assertEqual(len(session.calls), 2)

    def test_rewrite_propagates_lookup_error(self) -> None:
        session = Mock()
        session.lookup.side_effect = __import__(
            "pr_change_url"
        ).UrlError("not a local file: missing.py")
        with self.assertRaises(r.RewriteError):
            r.rewrite_html(
                '<a href="code:missing.py:1">x</a>',
                pr=14,
                session=session,
            )


if __name__ == "__main__":
    unittest.main()
