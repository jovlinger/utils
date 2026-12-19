#!/usr/bin/env python3
"""Map a local file and line range to a review-guide code URL.

Prints a GitHub PR Changes URL when the path is in the PR diff. If the file
is not in the PR (or no PR exists), prints a blob URL at the PR head (or
HEAD) with #Lstart-Lend.

Examples:
  pr_change_url.py spinme/shapes/viewport.py 78
  pr_change_url.py spinme/shapes/viewport.py 58 90
  pr_change_url.py --pr 14 spinme/shapes/viewport.py:58-90
  pr_change_url.py --anchor "ViewportShape (L58-L90)" spinme/shapes/viewport.py 58 90
"""

from __future__ import annotations

import argparse
import hashlib
import json
import subprocess
import sys
from pathlib import Path
from typing import List, Optional, Sequence, Tuple


class UrlError(Exception):
    """User-facing lookup failure."""


def run_cmd(argv: Sequence[str], cwd: Optional[Path] = None) -> str:
    """Run a command and return stripped stdout. Raises UrlError on failure."""
    try:
        proc = subprocess.run(
            list(argv),
            cwd=str(cwd) if cwd is not None else None,
            check=False,
            capture_output=True,
            text=True,
        )
    except OSError as exc:
        raise UrlError(f"failed to run {argv[0]}: {exc}") from exc
    if proc.returncode != 0:
        err = (proc.stderr or proc.stdout or "").strip()
        raise UrlError(f"{' '.join(argv)} failed: {err or proc.returncode}")
    return (proc.stdout or "").strip()


def git_root(start: Optional[Path] = None) -> Path:
    """Return the git toplevel for start (default: cwd)."""
    cwd = start if start is not None else Path.cwd()
    out = run_cmd(["git", "rev-parse", "--show-toplevel"], cwd=cwd)
    return Path(out)


def repo_relpath(path: Path, root: Path) -> str:
    """Repo-relative POSIX path. Raises UrlError if path is outside root."""
    resolved = path if path.is_absolute() else (Path.cwd() / path)
    try:
        rel = resolved.resolve().relative_to(root.resolve())
    except ValueError as exc:
        raise UrlError(f"path is outside git root: {path}") from exc
    return rel.as_posix()


def file_line_count(path: Path) -> int:
    """Count lines in a local text file."""
    if not path.is_file():
        raise UrlError(f"not a local file: {path}")
    text = path.read_text(encoding="utf-8", errors="replace")
    if text == "":
        return 0
    n = text.count("\n")
    if not text.endswith("\n"):
        n += 1
    return n


def parse_range_token(token: str) -> Tuple[str, int, Optional[int]]:
    """Parse PATH, PATH:START, or PATH:START-END."""
    if ":" not in token:
        return token, 0, None
    path, rest = token.rsplit(":", 1)
    if path == "" or rest == "":
        raise UrlError(f"bad range token: {token}")
    if "-" in rest:
        a, b = rest.split("-", 1)
        if not a.isdigit() or not b.isdigit():
            raise UrlError(f"bad range token: {token}")
        return path, int(a), int(b)
    if not rest.isdigit():
        raise UrlError(f"bad range token: {token}")
    return path, int(rest), int(rest)


def normalize_range(start: int, end: Optional[int], nlines: int) -> Tuple[int, int]:
    """Validate inclusive 1-based line range against local file length."""
    if start < 1:
        raise UrlError(f"start line must be >= 1, got {start}")
    stop = start if end is None else end
    if stop < start:
        raise UrlError(f"end line {stop} is before start {start}")
    if nlines == 0:
        raise UrlError("file is empty")
    if stop > nlines:
        raise UrlError(f"line {stop} is past end of file ({nlines} lines)")
    return start, stop


def path_sha256(relpath: str) -> str:
    """GitHub PR diff id: lowercase hex SHA-256 of the repo-relative path."""
    return hashlib.sha256(relpath.encode("utf-8")).hexdigest()


def github_owner_repo(root: Path) -> Tuple[str, str]:
    """Parse owner/repo from origin URL."""
    url = run_cmd(["git", "remote", "get-url", "origin"], cwd=root)
    url = url.rstrip("/")
    if url.endswith(".git"):
        url = url[: -len(".git")]
    if url.startswith("git@github.com:"):
        rest = url[len("git@github.com:") :]
    elif "github.com/" in url:
        rest = url.split("github.com/", 1)[1]
    else:
        raise UrlError(f"origin is not a GitHub URL: {url}")
    parts = rest.split("/")
    if len(parts) < 2 or not parts[0] or not parts[1]:
        raise UrlError(f"cannot parse owner/repo from origin: {url}")
    return parts[0], parts[1]


def lookup_pr(
    root: Path, pr: Optional[int]
) -> Optional[Tuple[int, str, List[str]]]:
    """Return (number, head_sha, files) or None if no PR can be resolved."""
    argv: List[str] = ["gh", "pr", "view"]
    if pr is not None:
        argv.append(str(pr))
    argv.extend(["--json", "number,headRefOid,files"])
    try:
        raw = run_cmd(argv, cwd=root)
    except UrlError:
        if pr is not None:
            raise
        return None
    data = json.loads(raw)
    number = int(data["number"])
    head = str(data["headRefOid"])
    files = [str(item["path"]) for item in data.get("files") or []]
    return number, head, files


def head_sha(root: Path) -> str:
    """Local HEAD sha."""
    return run_cmd(["git", "rev-parse", "HEAD"], cwd=root)


def changes_url(
    owner: str,
    repo: str,
    pr: int,
    relpath: str,
    start: int,
    end: int,
    side: str,
) -> str:
    """PR Changes URL with a line range on the right (R) or left (L) side."""
    digest = path_sha256(relpath)
    letter = "L" if side == "L" else "R"
    if start == end:
        frag = f"{letter}{start}"
    else:
        frag = f"{letter}{start}-{letter}{end}"
    return (
        f"https://github.com/{owner}/{repo}/pull/{pr}/changes"
        f"#diff-{digest}{frag}"
    )


def blob_url(
    owner: str, repo: str, sha: str, relpath: str, start: int, end: int
) -> str:
    """Blob URL at sha with #Lstart-Lend (or #Lstart for a single line)."""
    if start == end:
        frag = f"L{start}"
    else:
        frag = f"L{start}-L{end}"
    return f"https://github.com/{owner}/{repo}/blob/{sha}/{relpath}#{frag}"


def resolve_local_path(raw: str, root: Path) -> Path:
    """Find the local file from cwd or git root."""
    cand = Path(raw)
    if cand.is_file():
        return cand
    rooted = root / raw
    if rooted.is_file():
        return rooted
    raise UrlError(f"not a local file: {raw}")


class LookupSession:
    """Cached git/PR metadata for many path+range lookups."""

    def __init__(
        self, root: Optional[Path] = None, pr: Optional[int] = None
    ) -> None:
        self.root: Path = root if root is not None else git_root()
        self.pr: Optional[int] = pr
        self.owner: str
        self.repo: str
        self.owner, self.repo = github_owner_repo(self.root)
        self.found: Optional[Tuple[int, str, List[str]]] = lookup_pr(
            self.root, pr
        )
        if self.found is not None:
            self.sha: str = self.found[1]
        else:
            self.sha = head_sha(self.root)

    def lookup(
        self,
        raw_path: str,
        start: int,
        end: Optional[int],
        side: str = "R",
    ) -> Tuple[str, str]:
        """Return (url, kind) where kind is 'pr-changes' or 'blob'."""
        local = resolve_local_path(raw_path, self.root)
        rel = repo_relpath(local, self.root)
        nlines = file_line_count(local)
        start, stop = normalize_range(start, end, nlines)
        if self.found is not None:
            number, head, files = self.found
            if rel in files:
                return (
                    changes_url(
                        self.owner, self.repo, number, rel, start, stop, side
                    ),
                    "pr-changes",
                )
            return blob_url(self.owner, self.repo, head, rel, start, stop), "blob"
        return (
            blob_url(self.owner, self.repo, self.sha, rel, start, stop),
            "blob",
        )


def lookup_url(
    raw_path: str,
    start: int,
    end: Optional[int],
    *,
    pr: Optional[int],
    side: str,
    root: Optional[Path] = None,
) -> Tuple[str, str]:
    """Return (url, kind) where kind is 'pr-changes' or 'blob'."""
    session = LookupSession(root=root, pr=pr)
    return session.lookup(raw_path, start, end, side=side)


def html_anchor(url: str, label: str) -> str:
    """One review-guide code link."""
    return f'<a href="{url}" target="code">{label}</a>'


def build_parser() -> argparse.ArgumentParser:
    """CLI parser."""
    p = argparse.ArgumentParser(
        description=(
            "Print a review-guide URL for a local file and line range. "
            "PR Changes URL if the path is in the PR; otherwise blob."
        )
    )
    p.add_argument("spec", help="PATH, PATH:START, or PATH:START-END")
    p.add_argument("start", nargs="?", type=int, help="start line (1-based)")
    p.add_argument("end", nargs="?", type=int, help="end line (inclusive)")
    p.add_argument("--pr", type=int, default=None, help="PR number")
    p.add_argument(
        "--side",
        choices=("R", "L"),
        default="R",
        help="PR Changes side: R=new (default), L=old",
    )
    p.add_argument(
        "--anchor",
        default=None,
        help="if set, print an HTML <a target=code> with this label",
    )
    p.add_argument(
        "--json",
        action="store_true",
        help="print JSON {url, kind, path, start, end}",
    )
    return p


def parse_cli_range(
    spec: str, start: Optional[int], end: Optional[int]
) -> Tuple[str, int, Optional[int]]:
    """Combine PATH / PATH:START-END with optional positional lines."""
    path, tok_start, tok_end = parse_range_token(spec)
    if tok_start:
        if start is not None or end is not None:
            raise UrlError("do not mix PATH:START-END with positional lines")
        return path, tok_start, tok_end
    if start is None:
        raise UrlError("need a start line (PATH START [END] or PATH:START-END)")
    return path, start, end


def main(argv: Optional[Sequence[str]] = None) -> int:
    """CLI entry."""
    args = build_parser().parse_args(list(argv) if argv is not None else None)
    try:
        path, start, end = parse_cli_range(args.spec, args.start, args.end)
        url, kind = lookup_url(
            path, start, end, pr=args.pr, side=args.side
        )
        if args.json:
            stop = start if end is None else end
            payload = {
                "url": url,
                "kind": kind,
                "path": path,
                "start": start,
                "end": stop,
            }
            sys.stdout.write(json.dumps(payload, sort_keys=True) + "\n")
        elif args.anchor is not None:
            sys.stdout.write(html_anchor(url, args.anchor) + "\n")
        else:
            sys.stdout.write(url + "\n")
    except UrlError as exc:
        sys.stderr.write(f"pr_change_url: {exc}\n")
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
