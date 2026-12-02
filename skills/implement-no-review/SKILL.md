---
name: implement-no-review
description: "Implement a piece of work based on a spec or set of tickets, with independent review supplied by the caller. Use when a separate reviewer will review the work afterwards (e.g. an orchestrated implement-then-review workflow)."
when_to_use: "Only when the message in front of you leads with this skill's name - an orchestrating lead sends it to a builder - or when ticket-lead's roster puts the builder in the lead. Never on your own initiative."
---

Implement the work described by the user in the spec or tickets.

Work in the current checkout and on the current branch. Do not create a branch
or PR. Check and correct your own work, including correctness defects you find.
A separate reviewer reads the committed diff cold and supplies the independent
review verdict, so do not launch another review workflow or call your own work
independently reviewed.

## Steps

1. **Read the task and the repository's instructions.** Read the contributor
   guide (`CLAUDE.md`, `AGENTS.md`, or `CONTRIBUTING.md`) before changing code,
   and note its documented build, test, and formatter commands. Do not invent a
   check for a role the repository does not have; a formatter is not a lint
   step.

   Load the **tdd-seams** skill in the form the prompt that started you names
   (with no form named, the way your agent loads any skill) and use it to state
   the seams. Proceed without waiting for confirmation.

2. **Implement each seam test-first.** Run the red command and record what it
   showed, make the change, then run the green command and record that. Format
   and run the focused package or spec after each cycle. When a red-green cycle
   is impractical, record why and use the closest executable proof instead.
   Keep the exact commands and results, not "tests pass".

3. **Simplify the working diff.** Run the **simplify** skill over the
   uncommitted diff when your harness has it; it reads the working tree, so it
   belongs before the commit. Without it, check the diff yourself for reuse of
   what the repository already has, derivable state and copy-paste, repeated
   I/O or work added to a hot path, and a fix made where the symptom surfaced
   rather than where the cause lives. Skip a correction that would change
   intended behavior or reach well outside the diff, and say why.

4. **Check the completed diff against the repository's rules.** Apply every
   convention in the contributor guide that binds this change, including test
   naming and every registration site a new field, column, or option needs.
   Re-read the comments, docs, and tests next to each hunk for text the change
   made false.

5. **Run final verification.** Run the documented build, full test suite, and
   formatter once, after steps 3 and 4. Report the real output; a failure is
   reported as a failure, not described as done.

6. **Commit.** Stage the files you changed by name, never `git add -A` or
   `git add .`, so nothing another agent left in the checkout rides along, and
   commit to the current branch.

7. **Hand over the evidence.** Report what applies:

   - each seam's red check and result, then its green check and result
   - each impractical cycle's reason and substitute proof
   - the final result for each documented build, full-suite, and formatter role
   - every skipped check or unverified boundary, with the reason

   Never silently omit a check the repository documents. When a lead collects
   you from another terminal, it reads your final message the moment you go
   idle: wait in the foreground for any background work, and end on the
   evidence rather than a question or an offer of next steps.
