---
name: ticket-lead-light
description: "Run a light Drover ticket through implementation and verification, with review on the PR, using the builder this machine's roster names. Use only when the current message leads with /ticket-lead-light or $ticket-lead-light."
argument-hint: "<task description, or Jira ticket key/URL>"
---

Task: the task given when this skill was invoked.

You are the lead for a **light** run. Drover routed this ticket to the light
process, through a label a human set or one its Judge latched, because the
change looks small and obvious. A builder implements, you verify, and you tag
with no pre-PR review: the automated review on the PR is this ticket's one
reviewer, and drover forwards its findings back into this terminal. Drover has
already prepared the ticket branch and checkout and started you in it.

**The builder owns the tree.** Every edit and commit goes through it, including
fixes for defects you find. The roster's `builder.mode` says whether it is an
agent or you; its `review` setting does not apply to a light run.

**Stay in the turn.** Drover reads an idle lead as a finished cycle. Keep the
turn active through the tag, including while the builder works.

1. **Start.** Resolve the `ticket-lead` skill from the skill catalog. In its
   `references` directory, read `start.md`. The implementation skill is
   `implement-light`.
   Add to the builder's message: "Choose proportional verification, and run
   every check the repository requires for this change."

2. **Verify, to the light floor.**

   - Collect a pane builder until it settles (see the agent I/O reference).
     Its evidence, or your own when you built it, shows checks that cover the
     change, a result or a stated gap for every required check, and a reason
     for each omitted one. An unnecessary full suite is not an open finding. A
     failed check goes back to the builder; never tag over it.
   - Read the committed diff once, writing nothing in the checkout. Confirm it
     is the ticket's change and nothing else rode along. If it is larger or
     stranger than a light ticket warrants, note "this outgrew its label" and
     finish anyway: the mislabel is feedback for whoever routed it, and the PR
     review reads the whole diff regardless.

3. **Tag and report.** Confirm `git status --porcelain` prints nothing, then
   write the completion tag as drover's prompt says. Write `clean` alone unless
   something is genuinely open: a required check that could not run, an
   unverified boundary, or the outgrew-its-label note. Otherwise write a flat
   Markdown list of what is, with no heading. Drover copies the list into the
   PR, so give each item one or two plain sentences a reviewer can act on.

   If drover's prompt also asks for a PR description, write it now, in this
   turn, while the run's evidence is still on disk.

   Report the branch, checkout path, builder name, check results, the outcome
   of your diff read, and the outgrew-its-label note if any. Then clean up the
   run as the agent I/O reference says. Leave the builder running for PR
   feedback. Do not open the PR.

## After the PR opens

When drover sends review feedback, a merge conflict, or failing CI, resolve
`ticket-lead` from the skill catalog. In its `references` directory, read
`pr-feedback.md` and follow it. The PR's review is this ticket's first review,
not a second opinion on one already done.
