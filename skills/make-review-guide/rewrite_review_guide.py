#!/usr/bin/env python3
"""Rewrite a review-guide HTML template into linked GitHub URLs.

Template code hrefs use local citations:

  href="code:spinme/shapes/viewport.py:78"
  href="code:spinme/shapes/viewport.py:58-90"
  href="code:spinme/shapes/viewport.py:58-90:L"

The rewriter asks pr_change_url for a PR Changes URL when the path is in
the PR, otherwise a blob URL at the PR head (or HEAD). file:// and
in-document hrefs are left alone.

Examples:
  rewrite_review_guide.py --pr 14 review-guide.template.html -o review-guide.html
  rewrite_review_guide.py review-guide.template.html > review-guide.html
"""

from __future__ import annotations

import argparse
import re
import sys
from pathlib import Path
from typing import Any, Match, Optional, Sequence, Tuple

import pr_change_url as urls

CODE_HREF_RE = re.compile(r"""href=(["'])code:([^"']+)\1""")


class RewriteError(Exception):
    """User-facing rewrite failure."""


def parse_code_spec(spec: str) -> Tuple[str, int, Optional[int], str]:
    """Parse PATH:START, PATH:START-END, optional trailing :R or :L."""
    side = "R"
    body = spec
    if body.endswith(":R") or body.endswith(":L"):
        side = body[-1]
        body = body[:-2]
    try:
        path, start, end = urls.parse_range_token(body)
    except urls.UrlError as exc:
        raise RewriteError(str(exc)) from exc
    if start < 1:
        raise RewriteError(
            f"code: href needs PATH:START or PATH:START-END, got {spec}"
        )
    return path, start, end, side


def rewrite_html(
    html: str,
    *,
    pr: Optional[int],
    root: Optional[Path] = None,
    session: Optional[Any] = None,
) -> str:
    """Replace every code: href with a PR Changes or blob URL."""
    lookup: Any = (
        session
        if session is not None
        else urls.LookupSession(root=root, pr=pr)
    )

    def repl(match: Match[str]) -> str:
        quote = match.group(1)
        spec = match.group(2)
        path, start, end, side = parse_code_spec(spec)
        try:
            url, _kind = lookup.lookup(path, start, end, side=side)
        except urls.UrlError as exc:
            raise RewriteError(f"{spec}: {exc}") from exc
        return f"href={quote}{url}{quote}"

    try:
        out = CODE_HREF_RE.sub(repl, html)
    except RewriteError:
        raise
    leftover = CODE_HREF_RE.search(out)
    if leftover is not None:
        raise RewriteError(f"unrewritten code href: {leftover.group(0)}")
    return out


def read_input(path: Optional[str]) -> str:
    """Read template HTML from a path or stdin."""
    if path is None or path == "-":
        return sys.stdin.read()
    src = Path(path)
    if not src.is_file():
        raise RewriteError(f"not a file: {path}")
    return src.read_text(encoding="utf-8")


def write_output(path: Optional[str], text: str) -> None:
    """Write final HTML to a path or stdout."""
    if path is None or path == "-":
        sys.stdout.write(text)
        return
    Path(path).write_text(text, encoding="utf-8")


def build_parser() -> argparse.ArgumentParser:
    """CLI parser."""
    p = argparse.ArgumentParser(
        description=(
            "Rewrite review-guide template hrefs of the form "
            "code:PATH:START-END into PR Changes or blob URLs."
        )
    )
    p.add_argument(
        "input",
        nargs="?",
        default="-",
        help="template HTML path (default: stdin)",
    )
    p.add_argument(
        "-o",
        "--output",
        default="-",
        help="final HTML path (default: stdout)",
    )
    p.add_argument("--pr", type=int, default=None, help="PR number")
    return p


def main(argv: Optional[Sequence[str]] = None) -> int:
    """CLI entry."""
    args = build_parser().parse_args(list(argv) if argv is not None else None)
    try:
        html = read_input(args.input)
        out = rewrite_html(html, pr=args.pr)
        write_output(args.output, out)
    except (RewriteError, urls.UrlError) as exc:
        sys.stderr.write(f"rewrite_review_guide: {exc}\n")
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
