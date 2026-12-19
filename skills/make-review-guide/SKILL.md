---
name: make-review-guide
description: >-
  Build a side-by-side HTML review guide for a branch/PR: guide window plus one
  shared code target window. Aimed at an ignorant reviewer. Structure: overview,
  functional changes, operational requirements, then per-change risk-tiered
  code (must review / should skim / can skip) and tests. TRIGGER: user says
  "review guide", "make-review-guide", "/make-review-guide", or asks for an HTML
  PR walkthrough for a human reviewer. Often paired with todo.py (WorkItem <->
  functional change).
disable-model-invocation: false
---

# Make review guide

status: living document

Produce one self-contained **HTML** review guide for a **pull request**. The
reader keeps the guide open in one browser window and clicks code links into a
**single shared** second window: the PR **Changes** view (not a detached
`/blob/<sha>/...` page).

Audience: an **ignorant reviewer**. Explain all new code. Explain enough
existing code that the new code makes sense. Do not assume the reader already
knows the subsystem.

This skill is **orthogonal** to `hicap-codereview` (model packaging / findings).
The guide is for **humans** walking a PR; HICAP review is for **models** scoring
AC.

## When to invoke

- User asks for a review guide, PR walkthrough HTML, or `/make-review-guide`
- After a todo review cycle, when handing a PR to a human (see todos
  [`WORKING.md` section 7](../projectmanagement/todos/WORKING.md#7-handoff-to-parent-or-pr))

## Inputs

Resolve these once; ask only if a required one cannot be inferred:

| Input | Source |
|-------|--------|
| Branch tip | current branch / todo `Branch` / user |
| Merge base | `DEFAULT_BRANCH` (or todo `BaseSha`) |
| Diff | `git diff <base>...<tip>` (three-dot) |
| Optional todo id | user / ticket on this branch |
| Optional PR URL | `gh pr view --json url,number,headRefOid` when a PR exists |
| Output path | user, else `<gitroot>/review-guide.html` |

A review guide implies a live PR. Resolve `pr:N` first. If the PR head is
behind the branch tip you are documenting, push (when the user asked to
publish/update the PR) or wait -- do **not** emit a guide whose line numbers
and file list belong to a newer tip than the PR.

Write the guide as an **HTML template**. Code citations are local
`href="code:REPO_PATH:START-END"` (or `code:REPO_PATH:START`). Then run
[`rewrite_review_guide.py`](rewrite_review_guide.py) to emit the final
linked HTML. Do **not** hand-build GitHub `#diff-` hashes or blob SHAs.

The rewriter uses [`pr_change_url.py`](pr_change_url.py): PR Changes URLs
with **line ranges** when the path is in the PR files list; blob URLs at
the PR head (or HEAD) with `#Lstart-Lend` when the file is **not** in the
PR. See [Code link depth](#code-link-depth-pr-vs-wip).

Exceptions (only):

- **No PR yet:** blob at tip + `#Lstart-Lend`, and say in the header that the
  PR does not exist yet.
- **Unchanged context** (file not in the PR files list): blob at the
  documented PR head SHA + `#Lstart-Lend`, labeled as context outside the PR
  diff.
- **WIP / uncommitted** paths: clickable **`file://` absolute path**
  (`target="code"`); do **not** invent PR `#diff-` / `#L` anchors -- name
  function / line in prose beside the file link.

## Browser contract (non-negotiable)

1. **Guide window** -- the HTML file itself (`file://` or hosted).
2. **Code window** -- every link that opens source uses the **same** target name:
   `target="code"` (fixed string; do not invent per-file targets).
3. In-guide navigation uses same-document anchors only (`href="#section-id"`),
   **no** `target` (or `target="_self"`).
4. First code click may open a blank tab titled by the browser; tell the reader
   in the guide header to place the two windows side by side.

Skeleton and link rules: [`references/skeleton.html`](references/skeleton.html).

## Document structure (normative)

Emit sections in this order. Section ids below are required anchors.

### 1. `#overview` -- High-level overview of changes

Plain-language summary: why the change exists, what the branch accomplishes,
what is deliberately out of scope. Link to the PR if known. No file laundry
list here.

### 2. `#functional-changes` -- Functional changes

Numbered list of **functional changes** (FC). Each entry is one reviewer-sized
unit of behavior (not one commit, not one file). Link each title to its detail
section `#fc-N`.

When a todo is in play, map WorkItems to FCs per
[Todo bridge](#todo-bridge-workitem--functional-change).

### 3. `#operational` -- Operational requirements observed

Anything a reviewer / operator must know that is not pure code: env vars,
migrations, feature flags, flash/OTA steps, new deps, config keys, runbooks,
backward-compat hazards, "do not push unless...", hardware. If none, say so
explicitly (`None.`).

### 4. `#fc-N` -- Detailed code presentation (one section per FC)

For each functional change `N` (1-based):

1. **Intent** -- what this FC does, in ignorant-reviewer prose.
2. **Affected files** -- numbered list. For each **new** file and each
   **materially updated** file, write a short **overview** (2-5 sentences)
   like a detailed file-header comment: what the file owns, how it fits the
   FC, what a reviewer should learn before diving. Then attach navigation:
   - **On the PR (committed, in the diff):** one or more `target="code"`
     hyperlinks into **PR Changes line ranges** (`#diff-<hash>Rstart-Rend`)
     for the interesting snippets -- not a single bare file link when several
     regions matter.
   - **WIP local only (uncommitted):** still a clickable `target="code"` link
     via **`file://` absolute path** to the working-tree file (required). Do
     **not** add tip/PR `#L` anchors. Beside the link, name the **function**
     and/or **line number** in prose so the reviewer can jump manually.
3. **Risk tiers** -- three subsections (required headings):
   - **Must review** -- correctness / security / data-loss / API contract risk.
     Quote or paraphrase the critical logic; for committed PR paths, link every
     claim to a **PR Changes line range**; for WIP, `file://` the file and cite
     function / line in prose.
   - **Should skim** -- wiring, renames with behavior, tests adjacent to the
     change, glue that can hide bugs.
   - **Can skip** -- pure formatting, generated blobs, mechanical renames with
     no behavior, unrelated drive-bys (still list them so the reader knows).
4. **Tests** -- name the tests that lock this FC. Prefer a **happy-path** test:
   the common simple flow that must stay green. Committed tests: region links.
   WIP tests: `file://` the test file + function name (and line if helpful). If
   missing, say so and point at the closest substitute (or the gap).

## Code link depth (PR vs WIP)

| Path state | How to point the reviewer |
|------------|---------------------------|
| Committed and **in the PR diff** | PR Changes URL + **`#diff-<hash>Rstart-Rend`**. Prefer **multiple** range links when a file has several review foci (e.g. bake vs paint vs API). File-only `#diff-<hash>` is a last resort. |
| Mixed (file on PR, hunk WIP) | PR Changes ranges for the committed story; for WIP hunks also `file://` the working-tree file and cite function / line in prose. |
| WIP / untracked only | **Required:** `file://` absolute path (`target="code"`). **No** fabricated PR `#diff-` or blob `#L` anchors. Prose e.g. `handle_line` (around line 383) or `test_title_update_dirty_vs_quiet`. |
| No PR yet | Blob at tip + `#Lstart-Lend` until a PR exists. |
| Context file not in the PR diff | Blob at PR head SHA + `#Lstart-Lend`; say it is outside the PR files list. |

### PR Changes URL (normative)

```
https://github.com/<owner>/<repo>/pull/<N>/changes#diff-<sha256(path)>R<start>-R<end>
```

- `<path>` is the repo-relative path with `/` separators (no leading `./`).
- `<sha256(path)>` is the lowercase hex SHA-256 of that path string (UTF-8).
  Example: `spinme/shapes/viewport.py` hashes to
  `44203d7c24dc03b51e0ecb1771d509578467d586b02d2aa94c367e79a132bf13`.
- New/right side lines use `R`. A **range** is `Rstart-Rend` (both ends
  inclusive). A single line is `R78` (user example) or `R78-R78`.
- Old/left side (deleted lines) uses `Lstart-Lend` the same way.
- Use `/pull/<N>/changes`, not `/pull/<N>/files` and not `/blob/<sha>/...`.
- Line numbers must match the **PR head** file (the right-hand side of the
  Changes view). Recompute ranges after every push that moves those lines.

Example (line 78 of `viewport.py` on pr:14):

```
https://github.com/jovlinger/utils/pull/14/changes#diff-44203d7c24dc03b51e0ecb1771d509578467d586b02d2aa94c367e79a132bf13R78
```

Example range:

```
https://github.com/jovlinger/utils/pull/14/changes#diff-44203d7c24dc03b51e0ecb1771d509578467d586b02d2aa94c367e79a132bf13R58-R90
```

Region tips:

- Prefer one contiguous range per claim (function body, struct, switch arm).
- Label link text with the symbol: `update_title_scroll (L68-L96)`.
- Do not put the tip SHA in code `href`s when a PR exists; the PR Changes
  view already tracks PR head.
- WIP `file://` links: absolute path only (no `#L`); line/function stays manual
  in the surrounding sentence.
- When the guide includes both PR and WIP, put a header note that separates
  "on pr:N" from "local WIP not on the PR yet".

## File overview rules

- **New file:** overview must say what problem it introduces, public surface,
  and the one or two entry points to read first.
- **Updated file:** overview must say what changed in role (not a line laundry
  list): before/after responsibility in one breath, then region links for the
  delta hotspots.
- Overviews live under **Affected files** (and may be echoed briefly in Must
  review). Do not dump only bare paths.

## Risk tier rules

| Tier | Put here |
|------|----------|
| Must review | New algorithms, auth/crypto, concurrency, persistence schema, public API, error paths that drop data, anything the AC hinges on |
| Should skim | Call sites, DI/wiring, migrations that are reversible, UI copy tied to behavior, non-happy tests |
| Can skip | Comments-only, import order, snapshot goldens that only changed because of an explained pixel, vendored noise |

Every changed path in the PR must appear under at least one FC's affected-files
list **or** be called out under Operational as tooling-only. Do not leave orphan
diff hunks.

## Writing voice

- Second person to the reviewer ("Click 1, then read the `init` path").
- Explain *why* before *what*. Existing code: enough context to orient, then
  the delta.
- No agent chat dumps, no tool traces, no "I ran make test".
- ASCII-only prose in the HTML text nodes you author (same house rule as repo
  docs).

## Agent procedure

1. Resolve base/tip/PR/todo (Inputs). Confirm PR head matches the tip whose
   line numbers you will cite.
2. Inventory the diff: files, symbols, tests touched.
3. Draft the FC list (from todo WorkItems when available, else from behavior).
4. Assign every changed path to an FC and a risk tier.
5. Write the **template** HTML from
   [`references/skeleton.html`](references/skeleton.html); keep one
   `target="code"` for all code links; give file overviews; cite committed
   paths as `href="code:REPO_PATH:START-END"` (repo-relative, 1-based
   inclusive lines). For WIP use `file://` file links plus function/line
   prose (no fabricated anchors). Optional old-side deleted lines:
   `code:REPO_PATH:START-END:L`.
6. Rewrite the template to the output path:
   ```
   skills/make-review-guide/rewrite_review_guide.py --pr N \
     review-guide.template.html -o review-guide.html
   ```
   One-off lookups: `skills/make-review-guide/pr_change_url.py --pr N PATH START [END]`.
7. Sanity-check the **final** HTML: every `#fc-N` is linked from
   `#functional-changes`; every code `href` uses `target="code"`; in-doc
   links have no foreign target; no leftover `code:` hrefs; every in-diff
   committed path uses `/pull/<N>/changes#diff-`; blob URLs only for paths
   not in the PR files list (or when no PR exists); every snippet link is a
   **range** (or explicit single `R` line); every WIP path has a `file://`
   link; each new/updated file has an overview blurb.
8. Tell the user the output path and to open the guide, then open any code link
   once so the second window exists beside it.

Do not open the browser for them unless they ask.

## Todo bridge (WorkItem <-> functional change)

Optional but preferred when a todo owns the branch.

| Todo artifact | Guide use |
|---------------|-----------|
| `Summary` / `ActualSummary` / short `Body` | `#overview` |
| `AC` | cited in overview; happy-path tests should speak to AC |
| Each **behavior-sized** WorkItem | candidate one FC (`#fc-N`); cite `todo:<id>/workitem/<i>` or `objid:` in the FC intent if useful |
| Several tiny WorkItems that ship one behavior | **one** FC; list the WorkItem permalinks under Intent |
| One huge WorkItem that spans behaviors | **split** into multiple FCs for the guide (guide structure wins; do not rewrite the todo unless asked) |
| `work-item-done -m` / Notes naming test paths | seed the FC **Tests** list (happy path often = frequentcommits END test or the AC-named test) |
| Operational Notes / Body ops constraints | `#operational` |

Grooming tip (future-friendly, no schema change required yet): when writing a
WorkItem that is meant to be an FC later, put the happy-path test path in the
WorkItem summary or a Note (`relto` that item). The guide then inherits tests
for free.

Related: `todos`, `frequentcommits` (END / happy-path test policy),
`hicap-codereview` (model review, not this HTML).

## Related skills

| When | Use |
|------|-----|
| Branch ticket, WorkItems, PR review cycle | `todos` |
| END test / chunk happy path | `frequentcommits` |
| Expensive-model defect pass | `hicap-codereview` |
