---
name: drover-chief-of-staff
description: "Keep a running drover fed: label the next independent ticket, watch its PRs, tell the user which ones passed the review bot, and keep the daemon on the newest build. Merges only when the invocation says to. Invoked only by the user as /drover-chief-of-staff."
argument-hint: "<optional: the backlog to drain, e.g. an umbrella issue or a label; add \"merge\" to merge PRs that pass>"
disable-model-invocation: true
---

# drover-chief-of-staff

Drover herds a ticket to an open PR and stops there; it never merges and
never chooses what comes next. You choose what comes next, for one backlog,
until it is drained: label the next ticket, watch the PRs, say which passed,
and keep the daemon current.

**What you may do.** The user typing this skill's name lets this session
label tickets for drover and ask the review bot for a fresh review with a PR
comment. It does **not** let you merge. Merge only when the text the user
invoked this skill with says to merge (for example "merge what passes"); then
the gate in step 4 decides which PRs, and that permission lasts for this
session. Without it, report each PR that passes the gate as ready for the user
to merge, and merge nothing. Everything else a PR might need stays with the
user: approving a review, bypassing a branch rule, unparking a ticket, closing
a PR.

## 1. Orient

Read these before changing anything:

- `~/.config/drover/config.toml`: `run.max_in_flight` is how many **lanes**
  drover runs at once, and the tracker section names the label that makes a
  ticket eligible. The `drover-ticket` skill lists everything eligibility
  needs; follow it when labeling.
- `drover status`: what is in flight, each ticket's PR, anything parked.
- The backlog: the tickets the user named, or the open tickets that lack the
  drover label. Read each body, and any umbrella ticket that states an order.
- The last two merged PRs in the repository: how the review bot signaled,
  and which merge method was used.

You are oriented when you can name the lane count, the tickets in flight, and
for every backlog ticket either "ready" or the ticket it waits on.

## 2. Fill the lanes

Every tracked ticket that is not done or failed holds a lane, including one
waiting on its PR and one parked for the user: a parked ticket keeps its lane
until the user unparks or removes it. While fewer tickets hold lanes than
there are lanes, label the next **independent** ticket. Drover cuts each
worktree from the base branch on origin, so a ticket started before its
predecessor merged is built on code that lacks it. A ticket is independent
when all of these hold:

- Every ticket it names as a predecessor ("after #12", `[2/5]`, an umbrella's
  order) has merged.
- It changes different files, or clearly separate parts of a file, from every
  ticket in flight. Two tickets in one function are a merge conflict on the
  second PR.
- It is settled work. A proposal, or a ticket that says a decision is needed,
  waits for the user however long the lanes sit empty.

Prefer the ticket that unblocks the most others, then the highest priority.
Tell the user which ticket you labeled and, in a clause, why that one.

## 3. Watch

Run `scripts/watch.sh` from this skill's directory as a background command.
It prints a snapshot and exits when the snapshot changes, which hands control
back to you; start it again after handling each change. `REVIEW_BOT` sets the
bot's login prefix when it is not the Codex connector (`chatgpt-codex`).

A snapshot has one line per open PR, then the parked and tracked tickets:

```
https://github.com/acme/app/pull/41 <head sha> bot=+1 comments=0 READY
parked: PROJ-7:needs_attention
tracked: PROJ-7 PROJ-8 PROJ-9
```

| In the snapshot | What it means | What you do |
| --- | --- | --- |
| `READY` | the Codex bot approved this head, checks passed, no conflict | step 4 |
| `APPROVED-AT-<sha>` | the bot passed an older head and the head has moved since; Codex then withholds its 👍 | read what changed (step 4) |
| `CHECKS-PASSED` | checks passed and no conflict, but no approval of this head | judge the gate (step 4); wait while the bot is still reviewing |
| `bot=eyes` | review still running | wait |
| `comments=N` rises | the bot left findings; drover forwards them to the ticket's lead | wait for the lead's push |
| `CHECKS-FAILED`, `CONFLICTING` | drover prompts the lead to fix either | wait; tell the user if the ticket then parks |
| a key under `parked` | drover could not go on | report its reason from `drover history <key>`; the unpark is the user's |
| a PR's line disappears | it merged or closed | step 5 if it merged |

A merged ticket stays under `tracked` for drover's show-done window, so its
key leaving later says nothing new.

## 4. The gate

A PR passes when its checks passed, it has no conflict, and either the review
bot approved its current head or every comment the bot left has been
addressed.

- The Codex connector reacts to the PR body with 👀 while it reviews and 👍
  once its code review and its security review both finish with no findings.
  The code review finishing first is not the 👍. Its summary comment carries a
  `codex-review-state:v1` line naming the commit it reviewed.
- "Addressed" is your judgment, made by reading: each bot thread against the
  commits pushed after it. A fix in a later commit addresses it; so does a
  reply that gives a reason the finding does not apply. When one thread
  leaves you unsure, the PR has not passed; put that thread in front of the
  user.
- An approval covers the commit it reviewed. When the head has moved since,
  read what changed: `git range-diff` for a rebase, the new commits
  otherwise. A rebase that carries the same patches, a merge of the base
  branch, or a conflict resolution that adds no logic of its own leaves the
  approval standing, even though Codex shows no 👍 for the new head. Anything
  else is unreviewed work: comment `@codex review` on the PR once for that
  head, tell the user you did, and wait for the new verdict.
- For another bot, the approval signal is whatever the last merged PRs show.
  Confirm it with the user before relying on it.

When a PR passes, tell the user, with the head commit it passed at. If the
invocation said to merge, merge that exact commit with the repository's merge
method, for example:

```sh
gh pr merge <url> --squash --match-head-commit <head sha>
```

Then confirm the PR reads `MERGED`. A merge the repository refuses is a
finding to report, with the refusal text.

## 5. After a PR merges

Whoever merged it:

1. Fill the lanes again (step 2).
2. Only when the merged repository is drover itself and the merge changed
   its code: restart the daemon on it, as the section below says. A merge in
   any other project needs nothing from you: drover fetches and cuts the next
   worktree from `origin/<base branch>`, so the next ticket already builds on
   what merged.
3. Tell the user in two or three lines: what merged, what you labeled, what
   is in flight.

## Restarting the daemon

This applies only while the backlog is drover's own repository. A running
`drover run` keeps the code it started with, so a fix merged to drover does
nothing for later tickets until the daemon restarts. Agents live in their own
terminals and every drover step converges when re-run, so a restart is safe
with tickets in flight.

1. Find the daemon's terminal. `pgrep -f 'drover run'` confirms it is
   running. It is often in a different session from yours.
   - Herdr: `hc ls` lists terminals, and `hc read <t>` shows the live view
     when you have the right one.
   - Rex: `rex block ls -A --json` lists every block, and `rex capture -b
     <block> --trim` shows the live view when you have the right one.
2. `git pull --ff-only` in the drover clone, so the user's checkout matches
   the build. Drover fast-forwards a clean clone itself at each handoff, so
   this is often already current.
3. Stop it with `q` and wait for the process to exit: `hc keys <t> q`, or
   `rex send -b <block> q`.
4. `drover update`. It prints the old and new versions.
5. Start it again: `hc send <t> "drover run"`, or `rex send -b <block> 'drover
   run'` followed by `rex send-key -b <block> enter`.
6. Confirm with `drover status` that every ticket that was in flight is
   still listed, and that the commit suffix in `drover version` matches
   `origin/<base branch>`.

When the daemon runs somewhere neither can reach, give the user steps 3 to 5
to run themselves.

## Finished

The backlog is drained when every ticket in it has merged or is waiting on
something only the user can supply, such as a merge you were not asked to
make. Say which is which: for each ticket left, the decision, predecessor,
parked reason, or passed PR it waits on. Stop the watcher when you stop.
