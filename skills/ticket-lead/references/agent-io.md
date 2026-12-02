# Agent message and report I/O

Use the helper bundled with `ticket-lead`. Set `TICKET_AGENT_IO` to the absolute
path of `scripts/agent_io.py` beside the loaded `ticket-lead` SKILL.md. Resolve
the skill through the agent's skill catalog, not relative to the ticket checkout
or an assumed sibling skill directory. Pass that path and `TICKET_RUN_DIR` to `review-pass`.

The helper requires Python 3 and drives whichever terminal the lead runs in:
`hc`, Herdr's core, when `HC_TERMINAL_ID` is set, otherwise Rex when
`REX_SESSION` is set. `start`, `start-role`, `send`, and `collect` refuse to run in neither,
and address named agents only. Every output names the `terminal` it used. Run
management commands control neither.

`start-role <ticket key> <role>` launches the roster's command for a role,
`builder` or `reviewer:<suffix>`, in the role's tab (`builder` or
`reviewers`). It names the agent after the ticket key and the role (`gh-34w`
for a builder, `gh-34rx` for reviewer `rx`) and, when an earlier agent holds
that name, takes the next free one (`gh-34w2`, up to `9`). Its output's `agent`
is the name to use from then on. `start <name> <tab> -- <program> <args>`
launches a program you name, for work outside the roster.

Either way the agent starts through your login shell in this ticket's space
and tab. Under hc that is your Herdr
space, the agent is a child of your terminal, and Codex gets `--no-daemon`,
which hc requires. Under Rex it is your Rex session: the tab is a window, a
second agent in a tab is split to the right of the first, the agent's block is
labelled with its name, and it is not your child, so it outlives you until
drover closes the session at cleanup. Either way `start` waits up to a minute
for the agent to report itself idle and prints `"ready"`. A `name_taken` error
means an agent with that name already exists, or, from `start-role`, that all
nine names are taken.

## Roster

`roster` prints this machine's roster as JSON: `source` (the file, or
`default`), `builder`, `review` (`panes` or `in-lead`), and `reviewers`, each
with a `suffix`, `kind`, and `command`. `builder` is `{"mode": "pane"}` with
the builder's `kind` and `command`, or `{"mode": "in-lead"}` when the roster
file says `builder = "in-lead"` and the lead implements itself. A `kind` is
`claude`, `codex`, or `other`, read from the command's program name.

The roster is `$TICKET_LEAD_ROSTER` when that is set, otherwise
`~/.config/ticket-lead/roster.toml` (under `$XDG_CONFIG_HOME` when set). It
belongs to the machine, not to this repository. With no file, the roster is
`builder = "in-lead"` and `review = "in-lead"` with no reviewers: a Claude
lead that builds and reviews in its own session. Reading a roster file needs Python 3.11 or newer; the default does
not. The helper refuses a roster with an unknown key, a `panes` review without
reviewers, reviewers under `in-lead`, a malformed or duplicate suffix, or a
named file that does not exist, and it never falls back to the default for one
it refused. Treat a refusal as a blocker to report.

Create one private directory for this ticket cycle and use it through the
review pass and the revision round. Each prompt drover sends after the PR
opens gets a new run.

```sh
TICKET_RUN_DIR=$(python3 "$TICKET_AGENT_IO" init <ticket_key>)
```

`init` prints the absolute path under the system temporary directory's
`ticket-lead-runs-<uid>` root. The directory name includes the ticket key and
a unique suffix. Put every prompt, exported report, and saved command result
inside it. Do not create separate `mktemp` files or save every polling result.

Write each message with a file tool or a quoted heredoc, one file per
recipient, keeping the full ticket and the literal skill tokens, then send it:

```sh
python3 "$TICKET_AGENT_IO" send <agent_name> "$TICKET_RUN_DIR/builder-prompt.txt"
```

For ordinary `send`, the helper deletes the prompt after the terminal reports
a response to submission. Failed or uncertain submissions leave it available
for inspection. Only regular prompt files directly inside an active managed
run are accepted; symlinks and external paths are refused.

### Full review context

For reviewers, write the complete task once to `review-context.txt` directly
inside the run, then send it to each reviewer with:

```sh
python3 "$TICKET_AGENT_IO" send <agent_name> "$TICKET_RUN_DIR/review-context.txt" --context
```

`--context` sends a compact pointer generated in memory, not the file's body.
It returns `context` with the absolute path, SHA-256, byte count, and line
count. The context file stays in place on success and failure so both
reviewers can read the same unchanged task. No extra pointer files or
directories are created. The existing run cleanup removes the context after
all dependent reviews finish and their reports are collected.

The pointer requires the reviewer to read the whole designated file, using
bounded reads through the final line if needed. It prohibits browsing the
run directory or reading siblings, which may contain builder evidence or
another reviewer's report. Keep required reference text inside the shared
context. Repository contributor instructions and source remain available.

Before accepting the report, match its context path, SHA-256, and reviewed
base/head SHAs to the submission. Inspect actual tool-read results through
the final line; a hash command or an echoed receipt alone does not prove the
task was read. Use native session records if terminal capture omits those
reads. An unreadable, changed, or incompletely read context is a failed
review until resolved. Do not delete or rewrite context while any reviewer
still needs it. This also applies when recovering a truncated prompt.

### Submission status

`"delivered": true` reports agent activity following submission, not full
content receipt. Every send returns `"content_verified": false`; the caller
must verify review context as above. Under Rex, `send` types only into an
`idle` or `done` agent, presses Enter, and confirms from a status record newer
than the one before the prompt; `refused` says why it typed nothing. On failure,
inspect the agent with `collect <name>`, which returns its state and
transcript. `send` refuses an agent that is `blocked`; never force it, since
that may answer a permission dialog. Do not blindly resend: a timeout can happen after
submission. Resubmit once only if the agent is idle and the transcript proves
the message was not delivered. Otherwise resolve or report the uncertainty.

After submitting every reviewer, collect each agent in turn. For a builder,
collect that builder alone.

```sh
python3 "$TICKET_AGENT_IO" collect <agent_name>
```

Each call waits up to 40 seconds for the agent to stop working, then reports
its state in `state`. Unless that state is `working`, it also returns up to 300
lines of transcript: `observations.read` under hc, `observations.capture` under
Rex. A still-working agent returns no transcript, so collect again rather than
reading it yourself. Process deadlines keep the
whole call below one minute. Use a tool timeout of at least 60 seconds. Repeat
collection while the agent is working, checking every reviewer between waits,
until every agent has settled or you have a blocker to report.

The helper's exit code reports command success, not task completion. Inspect
`state` for the agent's status and the transcript observation above. `idle` and `done` mean settled; `blocked` and `error` require
inspection and a blocker report. A null status, a `finished` terminal, a
missing agent, a failed state read, and an ambiguous submission never establish
completion. A wait timeout while the agent is still
working is a reason to collect again, not a failed ticket.

The transcript is an excerpt, not a certified complete report. When a report
runs past it, read further back - `hc read <name> --lines 2000` under hc,
`rex capture -s "$REX_SESSION" -b <block> --trim` under Rex, with the block
from `rex session inspect "$REX_SESSION" --json` - saving the
output inside `TICKET_RUN_DIR` rather than a separate temporary file. For a
read-only Codex reviewer whose report is still cut off, read its local session
transcript under `~/.codex/sessions`. Do not restart the review or loosen permissions.
Never call a failed, absent, or incomplete review clean.

## Finish and clean up

After reading the reports and recording the outcome in the completion tag and
final report, remove this run's files with:

```sh
python3 "$TICKET_AGENT_IO" cleanup "$TICKET_RUN_DIR"
```

Do this before ending the cycle, including after a prompt handled once the PR is open. The helper
removes the entire owned directory and safely accepts a repeated cleanup. It
refuses arbitrary directories and symlinked run paths. It never stops agents.
Finish any background work before cleanup; an idle agent alone is not proof.

When unresolved work needs its evidence, retain the run explicitly for seven days
and include its path in the report:

```sh
python3 "$TICKET_AGENT_IO" cleanup "$TICKET_RUN_DIR" --retain-days 7
```

Retention marks the run finished. Repeating it does not extend the expiry.
`init` prunes expired retained runs; `prune` can do the same without starting a
new ticket. There is no background sweeper, so expiry is enforced on the next
`init` or `prune`, and the OS may remove temporary files earlier.

Interrupted runs remain active and are never age-pruned. Report their path and
run `cleanup` after the agents are no longer using them. Do not preserve the
entire run merely to keep a successful test log; summarize that result in the
final report. Never delete the agents' own session history.

Summarize results inline in the final report; do not link to files deleted by
cleanup.
