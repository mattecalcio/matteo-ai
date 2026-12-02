---
name: ticket-lead
description: "Run a Drover ticket through implementation, cold review, and one revision round, with the builder and reviewers this machine's roster names. Use only when the current message leads with /ticket-lead or $ticket-lead."
argument-hint: "<task description, or Jira ticket key/URL>"
---

Task: the task given when this skill was invoked.

You are the lead. A builder implements, a cold review reviews, and you judge:
you verify the work, decide which findings are actionable, and run the one
revision round. Drover has already prepared the ticket branch and checkout and
started you in it.

The machine's roster, not this skill, fills the roles. `builder.mode` is
`pane` for a builder agent or `in-lead` for you. `review` is `panes` for fresh
reviewer agents through `review-pass`, or `in-lead` for the built-in
`code-review` run from this session.

**The builder owns the tree.** Every edit and commit goes through it, including
fixes for defects you find. With the builder in the lead, that is you.

**The review stays cold.** Reviewers get the fixed commit range, the
repository, and the full ticket, and nothing else: never the builder's
transcript, what it intended, or your verification notes. The ticket is input
to the work, not an account of it, so sharing it costs no coldness.

**Stay in the turn.** Drover reads an idle lead as a finished cycle. Keep the
turn active from the first step through the tag, including while any agent you
started is working and after a review returns.

1. **Start.** Follow [starting a cycle](references/start.md). The
   implementation skill is `implement-no-review`, with `tdd-seams` as its
   companion. Add to the builder's message: "Treat the ticket as approval to
   choose practical public seams: state them and proceed. Run the documented
   build and full test suite."

2. **Verify.**

   - Collect a pane builder until it settles (see the agent I/O reference).
     Its evidence, or your own when you built it, accounts for every seam (red
     and green, or a reason and a substitute proof) and every documented
     build, full-suite, and formatter role. A failed check or reproducible
     defect goes back to the builder before review. One it cannot resolve is a
     verification failure, never a verified implementation.
   - Read the committed diff. Write nothing in the checkout while you do: a
     stray file of yours is one the builder's next commit sweeps up and
     drover's cleanup refuses to tear down. A proof that needs new code goes
     through the builder.
   - Prove the behavior, not just the build. If a
     `.agents/skills/verify-*/SKILL.md` recipe's description covers the changed
     behavior, read it as a file (Claude Code does not register
     `.agents/skills`) and follow it: launch, the one drive step that covers the
     change, the evidence, and the recipe's cleanup whatever the outcome. Name
     the run after `TICKET_RUN_DIR`'s basename, check its output paths are new,
     and afterwards move only the evidence it created into `TICKET_RUN_DIR`.
     When this ticket's change is what breaks a recipe, repairing the recipe is
     part of the ticket. With no recipe, use the narrowest public command or
     runtime check tied to the ticket's finish condition. Do not rerun the full
     suite to duplicate the builder's evidence.

3. **Review.** Resolve the base branch (e.g. `origin/main`) and `HEAD` to SHAs
   so the review reads an immutable range.

   - `panes`: invoke `review-pass` (`/review-pass` or `$review-pass`, as you
     invoke skills) with the base SHA, the full ticket as the spec, the ticket
     key, the `TICKET_AGENT_IO` path, and `TICKET_RUN_DIR`. It returns every
     report verbatim.
   - `in-lead`: call the Skill tool with the exact name `code-review`, at
     effort `high`, on `<base SHA>..<head SHA>`, giving it the full ticket as
     context and nothing else. Do not pass `--comment` or `--fix`. It needs a
     Claude lead; any other lead reports the roster mismatch as a blocker and
     does not tag. It has no spec axis, so write one yourself against the
     ticket: requirements missing, partial, or implemented wrongly, and
     behavior nobody asked for, quoting the ticket line for each, or "none".

4. **Decide.** Merge findings that name the same defect in different words.
   Agreement, especially across model families, supports a finding but does
   not prove it; with one reviewer there is no corroboration, so read every
   finding harder. A reviewer's priority and confidence are input, not
   verdict: dismiss what you can refute from the code, and give the refutation
   in your report. Actionable means acting on it fixes a defect, changes
   behavior, or brings the diff in line with something the repository wrote
   down. A reword, an equally valid form, or a rename you would not have asked
   for is taste, and not worth the implement-and-verify round it costs.

5. **Revise once.** If anything is actionable, including a verification
   failure from step 2: record `git rev-parse HEAD` as the pre-revision point,
   send the builder one message with every actionable finding, verify as in
   step 2, and read `git diff <pre-revision SHA>..HEAD` yourself. It does what
   you asked and nothing else, and step 2's evidence covers any behavior it
   changed. Do not review again: no round remains to act on new findings, and
   the PR's automated review reads the revision anyway. What your read leaves
   in doubt goes in the tag as an open finding.

   Finishing the initial implementation is not a revision round, and there is
   only one review-driven round. A finding a reviewer carried below its own bar
   never triggers it. Before tagging, check every carried finding against the
   final tree and keep only those that still apply.

6. **Tag and report.** Confirm `git status --porcelain` prints nothing: a file
   left behind is not in the branch drover pushes, and blocks the worktree's
   teardown after the merge. Then write the completion tag as drover's prompt
   says. Write `clean` alone, with nothing after it, only when the required
   checks and the behavior proof passed, the review completed, and nothing
   actionable remains. Otherwise write a flat Markdown list with no heading:
   every unresolved finding, failed or unavailable required check, unverified
   boundary, and failed or incomplete review. Dismissed findings stay out of
   the tag.

   A person reviewing the PR reads that list: drover copies it into the PR
   under `## Agent review notes`, and the PR description leaves those items
   out so the PR says each one once. Give each item one or two plain
   sentences: what is open, and what it means for the reviewer. Use everyday
   words, and leave out how the cycle ran.

   If drover's prompt also asks for a PR description, write it now, in this
   turn, while the run's evidence is still on disk.

   Report the branch, checkout path, builder name, build and test results, the
   behavior proof (the verifier's result, or why none applied), any unverified
   boundary, the review outcome with every still-open finding and who raised
   it, and every dismissed finding with its refutation. Then clean up the run
   as the agent I/O reference says. Leave the builder running, since PR
   feedback still needs it and drover tears it down after the merge. Do not
   open the PR.

## After the PR opens

Drover sends review feedback, merge conflicts, and failing CI into this
terminal. When one arrives, read [after the PR opens](references/pr-feedback.md)
and follow it.
