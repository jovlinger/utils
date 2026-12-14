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

Produce one self-contained **HTML** review guide for a branch that is (or will
be) PR-merged into the repo default branch. The reader keeps the guide open in
one browser window and clicks code links into a **single shared** second window
(the PR / blob view).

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
| Optional PR URL | `gh pr view --json url` when a PR exists |
| Output path | user, else `<gitroot>/review-guide.html` |

Prefer a live PR URL for the PR itself. For **committed** paths on the PR tip,
use GitHub blob URLs at `<tip>` with **line regions** (`#Lstart-Lend`) -- see
[Code link depth](#code-link-depth-pr-vs-wip). Without a PR, same blob form at
tip. For **WIP / uncommitted** paths: clickable **`file://` absolute path** to
the working-tree file (`target="code"`); do **not** invent tip-SHA / PR
`#Lstart-Lend` anchors -- name function / line in prose beside the file link.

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
   - **On the PR / tip (committed):** one or more `target="code"` hyperlinks
     into **line regions** (`#Lstart-Lend`) for the interesting parts -- not a
     single bare file link when several regions matter.
   - **WIP local only (uncommitted):** still a clickable `target="code"` link
     via **`file://` absolute path** to the working-tree file (required). Do
     **not** add tip/PR `#L` anchors. Beside the link, name the **function**
     and/or **line number** in prose so the reviewer can jump manually.
3. **Risk tiers** -- three subsections (required headings):
   - **Must review** -- correctness / security / data-loss / API contract risk.
     Quote or paraphrase the critical logic; for committed code, link every
     claim to a **line region**; for WIP, `file://` the file and cite function
     / line in prose.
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
| Committed on PR tip | Blob (or PR) URL + **`#Lstart-Lend`**. Prefer **multiple** region links when a file has several review foci (e.g. bake vs paint vs API). File-only links are a last resort. |
| Mixed (file on tip, hunk WIP) | Tip regions for the committed story; for WIP hunks also `file://` the working-tree file and cite function / line in prose. |
| WIP / untracked only | **Required:** `file://` absolute path (`target="code"`). **No** fabricated tip `#L` anchors. Prose e.g. `handle_line` (around line 383) or `test_title_update_dirty_vs_quiet`. |

Region tips:

- Prefer one contiguous region per claim (function body, struct, switch arm).
- Label tip link text with the symbol: `update_title_scroll (L68-L96)`.
- Tip SHA in the blob URL must match the PR head (or the commit you document).
- WIP `file://` links: absolute path only (no `#L`); line/function stays manual
  in the surrounding sentence.
- When the guide includes both tip and WIP, put a header note that separates
  "on pr:N @ sha:..." from "local WIP not on the PR yet".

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

1. Resolve base/tip/PR/todo (Inputs).
2. Inventory the diff: files, symbols, tests touched.
3. Draft the FC list (from todo WorkItems when available, else from behavior).
4. Assign every changed path to an FC and a risk tier.
5. Write the HTML from [`references/skeleton.html`](references/skeleton.html);
   keep one `target="code"` for all code links; give file overviews; use tip
   line regions for committed code; for WIP use `file://` file links plus
   function/line prose (no tip `#L`).
6. Sanity-check: every `#fc-N` is linked from `#functional-changes`; every code
   `href` uses `target="code"`; in-doc links have no foreign target; every WIP
   path has a `file://` link; no tip `#L` on uncommitted-only paths; each
   new/updated file has an overview blurb.
7. Tell the user the output path and to open the guide, then open any code link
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
