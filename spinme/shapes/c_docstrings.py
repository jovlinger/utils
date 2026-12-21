"""Add C docstrings that list arguments, direction, and the return value.

The generator and the per-class emitters pass their C text through
annotate_c_docstrings, so generated C carries the same docstrings as the
text the tests compare with the emitters.
"""

from __future__ import annotations

import functools
import re
from typing import Any, Callable, List, Optional, Tuple

KEYWORDS = {"if", "for", "while", "switch", "return", "sizeof", "else", "do", "defined"}


def _split_args(argtext: str) -> List[str]:
    args: List[str] = []
    depth: int = 0
    cur: str = ""
    for ch in argtext:
        if ch in "(<[":
            depth += 1
        elif ch in ")>]":
            depth -= 1
        if ch == "," and depth == 0:
            args.append(cur.strip())
            cur = ""
        else:
            cur += ch
    if cur.strip():
        args.append(cur.strip())
    return args


def _arg_info(arg: str) -> Optional[Tuple[str, str, str]]:
    a: str = " ".join(arg.split())
    if a in ("", "void"):
        return None
    if a == "...":
        return ("...", "in", "variadic arguments")
    a = a.split("=")[0].strip()
    fp = re.search(r"\(\s*\*\s*([A-Za-z_]\w*)\s*\)", a)
    if fp:
        return (fp.group(1), "in", "callback")
    names = re.findall(r"[A-Za-z_]\w*", a)
    if not names:
        return None
    name = names[-1]
    arr = re.search(r"([A-Za-z_]\w*)\s*\[", a)
    if arr:
        name = arr.group(1)
    is_ptr = "*" in a or "[" in a or "&" in a
    is_const = bool(re.search(r"\bconst\b", a))
    lname = name.lower()
    if not is_ptr or is_const:
        direction = "in"
    elif lname.startswith("out") or lname.endswith("_out") or lname in ("out_n", "result"):
        direction = "out"
    else:
        direction = "inout"
    return (name, direction, a)


def _summary(name: str) -> str:
    base = name.split("::")[-1].lstrip("~")
    words = base.replace("_", " ").strip()
    if name.split("::")[-1].startswith("~"):
        return f"Destroy {name.split('::')[0]}."
    return f"{words[:1].upper() + words[1:]}."


def _make_doc(name: str, ret: str, args: str, indent: str) -> List[str]:
    lines = [f"{indent}/* {name} -- {_summary(name)}"]
    parsed = []
    for a in _split_args(args):
        info = _arg_info(a)
        if info:
            parsed.append(info)
    if not parsed:
        lines.append(f"{indent} * Arguments: none.")
    else:
        lines.append(f"{indent} * Arguments:")
        for pname, direction, decl in parsed:
            lines.append(f"{indent} *   {pname}: {direction}, {decl}")
    r = " ".join(ret.split())
    r = re.sub(
        r"\b(static|inline|extern|IRAM_ATTR|virtual|explicit|constexpr)\b", "", r
    ).strip()
    if r in ("void", ""):
        lines.append(f"{indent} * Returns: nothing. */")
    else:
        lines.append(f"{indent} * Returns: {r}. */")
    return lines


def _comment_before(lines: List[str], i: int) -> Optional[Tuple[int, int, str]]:
    """Return the block comment directly above line i.

    A blank line between the comment and the function means the comment
    describes something else, such as a struct, so it is not extended.
    """
    k = i - 1
    if k < 0 or lines[k].strip() == "":
        return None
    stripped = lines[k].strip()
    if stripped.endswith("*/") and not stripped.startswith(("/*", "*")):
        return None
    if ");" in stripped or stripped.endswith("{"):
        return None
    if stripped.endswith("*/"):
        s = k
        while s >= 0 and "/*" not in lines[s]:
            s -= 1
        if s < 0 or not lines[s].strip().startswith("/*"):
            return None
        return (s, k, "\n".join(lines[s : k + 1]))
    if stripped.startswith("//"):
        s = k
        while s > 0 and lines[s - 1].strip().startswith("//"):
            s -= 1
        return (s, k, "\n".join(lines[s : k + 1]))
    return None


def _find_functions(lines: List[str]) -> List[dict]:
    found: List[dict] = []
    n = len(lines)
    i = 0
    while i < n:
        raw = lines[i]
        stripped = raw.strip()
        if not stripped or stripped.startswith(("#", "//", "*", "/*")) or "(" not in stripped:
            i += 1
            continue
        j = i
        joined = stripped
        while "{" not in joined and ";" not in joined and j + 1 < n and j - i < 12:
            j += 1
            joined += " " + lines[j].strip()
        endchar = None
        cut = len(joined)
        for pos, ch in enumerate(joined):
            if ch in "{;":
                endchar = ch
                cut = pos
                break
        if endchar is None:
            i += 1
            continue
        head = joined[:cut].strip()
        if "=" in head.split("(")[0]:
            i = j + 1
            continue
        m = re.search(r"([A-Za-z_~]\w*(?:::[A-Za-z_~]\w*)*)\s*\(", head)
        if not m or (m.start() > 0 and head[m.start() - 1] in ".>"):
            i = j + 1
            continue
        if any(ch in head for ch in ('"', "'")):
            i = j + 1
            continue
        name = m.group(1)
        if name in KEYWORDS or name.split("::")[-1] in KEYWORDS:
            i = j + 1
            continue
        prefix = head[: m.start()].strip()
        if re.search(r"\(\s*\*\s*" + re.escape(name.split("::")[-1]) + r"\s*\)", head):
            i = j + 1
            continue
        if prefix == "" or prefix.startswith(("typedef", "return", "else", "case", "(")):
            i = j + 1
            continue
        args_start = head.find("(", m.start())
        depth = 0
        args_end = None
        for pos in range(args_start, len(head)):
            if head[pos] == "(":
                depth += 1
            elif head[pos] == ")":
                depth -= 1
                if depth == 0:
                    args_end = pos
                    break
        if args_end is None:
            i = j + 1
            continue
        tail = head[args_end + 1 :].strip()
        if tail and not re.fullmatch(r"(const|override|noexcept|final|\s)*", tail):
            if not tail.startswith(":"):
                i = j + 1
                continue
        found.append(
            {
                "start": i,
                "name": name,
                "ret": prefix,
                "args": head[args_start + 1 : args_end],
                "indent": raw[: len(raw) - len(raw.lstrip())],
            }
        )
        i = j + 1
    return found


def _drop_misplaced_struct_docs(text: str) -> str:
    """Remove argument lists that were appended to comments about structs."""
    pattern = re.compile(
        r"(/\*[^*\n]*?(?:is defined|are defined)[^*]*?)"
        r"\n \* Arguments:.*?\n \* Returns:[^\n]*?\*/",
        re.DOTALL,
    )

    def repl(match: "re.Match[str]") -> str:
        head = match.group(1).rstrip()
        return head + " */"

    return pattern.sub(repl, text)


def annotate_c_docstrings(text: str) -> str:
    """Return text with a docstring on every C function definition and declaration."""
    text = _drop_misplaced_struct_docs(text)
    trailing_newline = text.endswith("\n")
    lines = text.splitlines()
    edits = []
    for f in _find_functions(lines):
        doc_lines = _make_doc(f["name"], f["ret"], f["args"], f["indent"])
        cb = _comment_before(lines, f["start"])
        if cb is None:
            # A docstring separated by one blank line still documents this function.
            k = f["start"] - 1
            while k >= 0 and lines[k].strip() == "":
                k -= 1
            if k >= 0 and lines[k].strip().endswith("*/"):
                s = k
                while s >= 0 and "/*" not in lines[s]:
                    s -= 1
                block = "\n".join(lines[s : k + 1]) if s >= 0 else ""
                if (
                    s >= 0
                    and block.lstrip().startswith(f"/* {f['name']} --")
                    and "Arguments:" in block
                    and "Returns:" in block
                ):
                    continue
            edits.append((f["start"], "insert", doc_lines, None))
            continue
        low = cb[2].lower()
        if ("argument" in low or "param" in low) and "return" in low:
            continue
        if "is defined" in low or "are defined" in low:
            edits.append((f["start"], "insert", doc_lines, None))
            continue
        edits.append((cb[1], "extend", doc_lines[1:], cb))

    for pos, mode, payload, cb in sorted(edits, key=lambda e: e[0], reverse=True):
        if mode == "insert":
            lines[pos:pos] = payload
            continue
        close = lines[pos]
        if close.strip().endswith("*/"):
            idx = close.rfind("*/")
            lines[pos] = close[:idx].rstrip()
            lines[pos + 1 : pos + 1] = payload
        else:
            lines[pos + 1 : pos + 1] = payload
    out = "\n".join(lines)
    if trailing_newline:
        out += "\n"
    return out


def documented(fn: Callable[..., str]) -> Callable[..., str]:
    """Wrap an emitter so the C it returns has docstrings on its functions."""

    @functools.wraps(fn)
    def wrapper(*args: Any, **kwargs: Any) -> str:
        return annotate_c_docstrings(fn(*args, **kwargs))

    return wrapper
