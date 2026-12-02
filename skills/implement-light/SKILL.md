---
name: implement-light
description: "Implement a small piece of work directly - tests where the change warrants them, no test-first ceremony, no self-review verdict. Use for light-process tickets whose only review happens on the PR."
when_to_use: "Only when the message in front of you leads with this skill's name - an orchestrating lead sends it to a builder - or when ticket-lead-light's roster puts the builder in the lead. Never on your own initiative."
---

Implement the work described by the user in the spec or ticket.

Work in the current checkout and on the current branch. Do not create a branch
or PR. Check and correct your own work, including correctness defects you find.
The PR's reviewer supplies the independent review verdict, so do not launch
another review workflow or call your own work independently reviewed.

## Steps

1. **Read the task and the repository's instructions.** Read the contributor
   guide (`CLAUDE.md`, `AGENTS.md`, or `CONTRIBUTING.md`) before changing code,
   and note its documented build, test, and formatter commands. Do not invent a
   check for a role the repository does not have; a formatter is not a lint
   step.

   Decide whether the change warrants a test. A behavior change gets one that
   pins it. A rename, comment, or config tweak may need none; keep the reason
   for the report.

2. **Make the change.** There is no test-first mandate. Make the smallest
   change that completes the task, with the tests chosen in step 1.

3. **Simplify the working diff.** Run the **simplify** skill over the
   uncommitted diff when your harness has it; it reads the working tree, so it
   belongs before the commit. Without it, read the diff once for dead code,
   needless duplication, and a fix made where the symptom surfaced rather than
   where the cause lives.

4. **Check the completed diff against the repository's rules.** Apply every
   convention in the contributor guide that binds this change, including test
   naming and every registration site a new field, column, or option needs.
   Re-read the comments, docs, and tests next to each hunk for text the change
   made false.

5. **Verify in proportion.** Run the checks that cover the changed behavior and
   every check the repository or caller requires for this change. A documented
   command is not automatically required for every edit: use the full suite when
   it is required or when focused tests cannot cover the affected behavior, and
   a prose-only change may need only the formatter. Fix failures the change
   caused and rerun what they affected.

6. **Commit.** Stage the files you changed by name, never `git add -A` or
   `git add .`, so nothing another agent left in the checkout rides along, and
   commit to the current branch. Afterwards `git status --porcelain` prints
   nothing: remove anything you created that is not part of the change, and
   name in your report any file you did not create that is in the way.

7. **Hand over the evidence.** Report the checks you chose and their results,
   every test added or why the change needed none, and every skipped check or
   unverified boundary with the reason. Keep a required check that could not
   run apart from a check that was unnecessary. When a lead collects you from
   another terminal, it reads your final message the moment you go idle: wait
   in the foreground for any background work, and end on the evidence rather
   than a question or an offer of next steps.
