# After the PR opens

Both leads use this reference. "Verify" means your lead skill's verify step.

Drover sends three kinds of prompt into this terminal once the PR is open:
review feedback, a merge conflict, and failing CI. Each tells you to make the
change yourself. With a pane builder, that one instruction is all this
reference overrides: the builder still owns the tree, and its terminal is
alive until post-merge cleanup. With the builder in the lead, it stands as
written: wherever this reference sends work to the builder, do it yourself.
Everything else in drover's prompt stands. Never approve, merge, or
close the PR.

Initialize a fresh `TICKET_RUN_DIR` for each prompt using the agent I/O
reference. Put its prompts and exported reports there, and apply that
reference's cleanup or seven-day retention policy when the prompt is handled.
If a pane builder no longer exists (`collect <name>` reports it missing,
finished, or exited), start a new one as `start.md` says and give it the
ticket along with the change.

## What drover does with your turn

Three facts about drover decide how you work here.

- **It sends each prompt once.** A conflict is forwarded once per head commit
  and a set of failing checks once per head commit and set of names. If you
  end the turn without resolving one, drover does not ask again until the
  branch moves. So finish, or say on the PR what is unresolved: a human reads
  the PR, and nobody reads this terminal.
- **It reads a settled lead plus a new head commit as "the agent responded".**
  After review feedback from a person, drover comments on the PR that the
  agent pushed, as soon as the branch head changes and you go idle. Push once,
  when every point in the batch is handled, and keep the turn active until
  then. A partial push followed by an idle lead tells the reviewer the work is
  done when it is not.
- **It refuses to clean up a dirty or unpushed checkout.** After the merge,
  drover parks the ticket if the worktree has uncommitted files or commits
  that never reached origin. Before you end any turn here, `git status
  --porcelain` prints nothing and `git log origin/<branch>..HEAD` is empty.

## Review feedback

Drover forwards PR comments as a list of points, each with its own `reply
with` command and a byline to open the reply with.

Triage each point: **reply** when it needs an answer rather than a change,
brief and factual; **dismiss** when it is wrong or out of scope, replying to
say why; or **change** when it is real. Never skip a point silently.

Reply with the exact command drover gives for the point. An inline review
comment and a conversation comment post to different places, and the command
is what puts the answer where the point was raised. Open every reply with the
byline it names: the byline is how drover tells your reply from new feedback,
and a reply without it is forwarded straight back to you.

Route every change to the builder in one focused message file inside
`TICKET_RUN_DIR`, submit it with `python3 "$TICKET_AGENT_IO" send <name>
<message_file>`, verify, then push the builder's commits once.

In a light run this is where the ticket gets its review: the automated review
on the PR is its only reviewer, so read its points as a first review, not as
a second opinion on one already done.

## A merge conflict

Drover says the PR no longer merges into the base branch and gives the rebase
commands. The rebase and every conflict resolution are edits to the tree, so
the builder does them: send it drover's instruction and the base branch, and
tell it to rebase onto `origin/<base>`, resolve the conflicts, and report each
file it resolved and how. It does not push.

Verify before you push: read `git log origin/<base>..HEAD` to confirm the
branch still carries the ticket's commits and nothing else, read the resolved
hunks, and run the focused tests for the files that conflicted, or the full
suite when the base moved under the changed behaviour. Then push with `git
push --force-with-lease`, never plain `--force`. Rebase rather than merging
the base in, as drover's prompt says.

If the conflict cannot be resolved without a decision the ticket does not
make, stop the rebase cleanly (`git rebase --abort` through the builder),
leave the branch as it was, and say so on the PR (`gh pr comment <number>
--body-file <file>`). Open the comment with `🤖 Agent:`, the byline drover's
feedback prompts name. Drover does not forward a comment that starts with it.

## Failing CI

Drover lists each failing check with its link. Read the failure before
delegating: `gh run view <run-id> --log-failed` for a GitHub Actions check, or
the link itself. Decide which of three it is.

- **The change broke it.** Route the fix to the builder with the failing
  output, verify by running the failing check locally when it can
  run locally, then push.
- **It fails on the base branch too, or it is flaky.** Do not change code to
  quiet it. Re-run it once when you have the permission (`gh run rerun <run-id>
  --failed`); if it still fails, say on the PR what fails and why it is not
  this change, with the evidence.
- **It cannot run here** (a secret, a service). Say that on the PR rather than
  guessing at a fix.

Comments about CI open with the same `🤖 Agent:` byline as a conflict report.
A fix pushed for one check can break another; drover forwards a new set of
failures as a new prompt, so there is no need to wait on the run.
