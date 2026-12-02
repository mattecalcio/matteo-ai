---
name: simplify
description: "Review the changed code for reuse, simplification, efficiency, and altitude cleanups, then apply the fixes. Keep the pass focused on quality; independent correctness review belongs to the caller."
metadata:
  targets: [codex]
---

Improve the quality of the changed code using the four angles below. Correct
in-scope defects you notice and verify the fixes. Do not launch a separate bug
hunt or issue an independent review verdict.

## Gather the diff

Run `git diff HEAD` first - this pass usually runs before the commit, and the
working tree is where the change lives. If the working tree is clean, fall back
to the committed range: `git diff @{upstream}...HEAD`, or `git diff
main...HEAD` / `git diff HEAD~1` when there is no upstream. If a branch, range,
or file path was passed as an argument, review that target instead. Treat this
diff as the whole scope: pre-existing issues on lines the diff did not touch
are not yours to fix.

## Review the four angles

Consider all four angles. A small diff can be covered in one pass. Use separate
passes when the diff's size or complexity makes an angle easy to miss.
For each finding note the file, line, what it costs (what is duplicated, wasted, or harder to maintain), and
the cheaper or simpler form.

### Reuse

Flag new code that re-implements something the codebase already has - search
shared/utility modules and the files adjacent to the change, and name the
existing helper to call instead.

### Simplification

Flag unnecessary complexity the diff adds: redundant or derivable state,
copy-paste with slight variation, deep nesting, dead code left behind. Name
the simpler form that does the same job.

### Efficiency

Flag wasted work the diff introduces: redundant computation or repeated I/O,
independent operations run sequentially, blocking work added to startup or hot
paths. Also flag long-lived objects built from closures or captured
environments - they keep the entire enclosing scope alive for the object's
lifetime (a memory leak when that scope holds large values); prefer a
class/struct that copies only the fields it needs. Name the cheaper
alternative.

### Altitude

Check that each change is implemented at the right depth, not as a fragile
bandaid. Special cases layered on shared infrastructure are a sign the fix
isn't deep enough - prefer generalizing the underlying mechanism over adding
special cases.

## Apply the fixes

Dedup findings that point at the same line or mechanism, then fix each
remaining one directly. Skip any finding whose fix would change intended
behavior, require changes well outside the reviewed diff, or that you judge a
false positive on a second look - note the skip and the reason rather than
arguing with it. After the fixes, re-run the focused tests covering what you
touched; a cleanup that breaks a test was a behavior change wearing a
disguise, and it gets reverted rather than patched forward. Finish with a
brief summary of what was fixed and what was skipped (or confirm the code was
already clean).
