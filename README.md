# Matteo AI

Matteo's AI skills and Codex agents, kept in one repository so every machine
runs the same ones. [Skillshare](https://github.com/runkids/skillshare) tracks
this repository and symlinks each skill into the tools that can load it.

## Layout

```
skills/<name>/SKILL.md      one skill per directory
agents/codex/<name>.toml    Codex subagent definitions
```

A skill's frontmatter says which tools receive it. `metadata.targets: [claude]`
syncs it to Claude Code only, `[codex]` to Codex only, and no `targets` key to
both. A skill with `disable-model-invocation: true` runs only when a prompt
names it; the model never picks it on its own. Claude Code's Skill tool also
refuses it, so a skill another agent hands to Claude by name carries its
timing in `when_to_use` instead.

## Install

After creating and pushing the GitHub repository, replace `YOUR_GITHUB_OWNER`
below with its user or organization. Track it in Skillshare, then sync it to
the configured tools. `--name matteo-ai` gives the tracked clone a stable name.

```bash
GITHUB_OWNER=YOUR_GITHUB_OWNER
skillshare install "git@github.com:${GITHUB_OWNER}/matteo-ai.git" --track --name matteo-ai -g
skillshare sync -g --dry-run
skillshare sync -g
```

Skillshare does not manage Codex agents. Copy them from the tracked clone:

```bash
mkdir -p ~/.codex/agents
cp ~/.config/skillshare/skills/_matteo-ai/agents/codex/*.toml ~/.codex/agents/
```

## Update

Pull the tracked clone directly and then sync:

```bash
git -C ~/.config/skillshare/skills/_matteo-ai pull --ff-only
skillshare sync -g
cp ~/.config/skillshare/skills/_matteo-ai/agents/codex/*.toml ~/.codex/agents/
```

`skillshare check -g` reports whether the clone is behind.

## Editing skills

Edit in your working clone. Keep edits out of the tracked clone under
`~/.config/skillshare`. A commit made in the tracked clone can conflict with
the next pull.

From your working clone, push the edit, then fast-forward the tracked clone
and sync. Git supplies the working clone's path:

```bash
WORKING_CLONE="$(git rev-parse --show-toplevel)"
git -C "$WORKING_CLONE" push origin main
git -C ~/.config/skillshare/skills/_matteo-ai fetch "$WORKING_CLONE" main
git -C ~/.config/skillshare/skills/_matteo-ai merge --ff-only FETCH_HEAD
skillshare sync -g
```

The local fetch works when the tracked clone's HTTPS remote does not. Other
machines pick the edit up with the Update steps above.

## Ticket chains for drover

[drover](https://github.com/stitchfix/drover) claims a ticket, prepares a
branch and checkout, opens a Herdr space or Rex session on it, and submits one
skill to the lead agent there. That skill runs the whole cycle. The lead starts
a `builder` for the agent that owns the tree, unless the roster puts the
builder in the lead, and, in a full run with pane reviewers, one `reviewers`
tab for the review pass. Drover opens the PR afterwards and forwards review
comments back to the lead.

Set the chain in drover's `herdr.ticket_skill` and `herdr.label_skills`; a
ticket whose label maps to `ticket-lead-light`, set by hand or latched by
drover's Judge, runs the light twin. Both leads start from
`ticket-lead/references/start.md`.

| Role | Full run | Light run |
| --- | --- | --- |
| Lead | `ticket-lead` | `ticket-lead-light` |
| Builder | `implement-no-review` with `tdd-seams` | `implement-light` |
| Review pass | the roster's: `review-pass` reviewer agents, or the built-in `code-review` run by a Claude lead | none; the PR's automated review is the only reviewer |
| Review of the revision round | the lead's own read, then the PR's automated review | not applicable |

No skill names a provider. Drover's `agent_kind` and `agent_args` choose the
lead, and a per-machine roster at `~/.config/ticket-lead/roster.toml` chooses
the builder (a command, or `"in-lead"` for the lead to implement itself) and
the review; `ticket-lead/references/agent-io.md` documents
it. Moving a role between Claude and Codex is a one-line edit on that machine,
with no skill change. A roster file needs Python 3.11 or newer; the default roster does not.

Both runs end with `pr-description`, which writes the PR body where drover
asks and opens nothing. It applies `technical-writing` to the prose and uses
no diagrams. `create-pr` follows the same section contract for a PR opened by
hand, so every PR has the same three sections, in plain words, and says each
fact once.

After the PR opens, drover sends the lead three kinds of prompt: review
feedback, a merge conflict, and failing CI.
`ticket-lead/references/pr-feedback.md` covers all three for both leads: the
builder still makes every change, and the lead pushes once, when the prompt
is fully handled.

The PR's automated review is whichever bot the repository runs: the Codex
connector, or the Claude GitHub app (`/install-github-app` in Claude Code).
Either posts as a bot, so drover's `bots` lane forwards it. A review run from
the lead's own account would post as you, and drover forwards your comments
only when they begin with `/drover`.

### All-Claude machine

The default roster: no file is needed. One Opus session implements the
ticket, verifies it, and runs the built-in `code-review` at high itself; the
review's finding agents start fresh, so it stays cold without separate
reviewer agents, and the lead adds the spec section the built-in review
leaves out. PR feedback reaches the agent that wrote the code.

```toml
[herdr]
agent_kind = "claude"
agent_args = ["--model", "opus", "--effort", "high", "--permission-mode", "auto"]
ticket_skill = "/ticket-lead"
pr_description_skill = "/pr-description"

[herdr.label_skills]
"process:light" = "/ticket-lead-light"
```

The equivalent roster, written out:

```toml
builder = "in-lead"
review = "in-lead"
```

For a separate builder agent instead, give `builder` its command, such as
`["claude", "--model", "opus", "--effort", "high", "--permission-mode",
"auto"]`. That needs the roster file, so Python 3.11 or newer.

### Codex-heavy machine

For a capped Claude budget beside unlimited Codex: Sol leads and builds, and
the one deliberate Claude spend is the second reviewer, for a second model
family's read.

The `/absolute/path/to/...` values below are placeholders. Replace them with
literal absolute paths only in your local configuration files. Keep
machine-specific paths out of this repository.

```toml
[herdr]
agent_kind = "codex"
agent_args = ["-m", "gpt-6.1-sol", "-a", "never", "-c", 'model_reasoning_effort="high"',
  "-c", 'default_permissions="lead"', "-c", 'permissions.lead.extends=":workspace"',
  "-c", 'permissions.lead.network.enabled=true',
  "--add-dir", "/absolute/path/to/repositories", "--add-dir", "/absolute/path/to/herdr-state",
  "--add-dir", "/absolute/path/to/herdr-config"]
ticket_skill = "$ticket-lead"
pr_description_skill = "$pr-description"

[herdr.label_skills]
"process:light" = "$ticket-lead-light"
```

```toml
# ~/.config/ticket-lead/roster.toml
builder = ["codex", "-m", "gpt-6.1-sol", "-a", "never", "-c", 'model_reasoning_effort="high"',
  "-c", 'default_permissions="builder"', "-c", 'permissions.builder.extends=":workspace"',
  "-c", 'permissions.builder.network.enabled=true', "--add-dir", "/absolute/path/to/repositories"]
review = "panes"

[[reviewers]]
suffix = "rx"
command = ["codex", "--no-alt-screen", "-m", "gpt-6.1-sol", "-a", "never",
  "-c", 'model_reasoning_effort="xhigh"', "-c", 'default_permissions="reviewer-net"',
  "-c", 'permissions.reviewer-net.extends=":read-only"',
  "-c", 'permissions.reviewer-net.network.enabled=true']

[[reviewers]]
suffix = "rc"
command = ["claude", "--model", "opus", "--effort", "high", "--permission-mode", "auto",
  "--disallowedTools", "Edit,Write,NotebookEdit"]
```

The lead and builder run without approval prompts. Under `on-request`, nearly
every `herdr`, `gh`, and tag command escalated to Codex's auto-review model,
which approved all 338 it saw across three tickets and spent about 23M tokens
of the Codex quota doing it. The `lead` profile grants what those commands need
instead: the worktree and `/tmp` (from `:workspace`), the network for `gh`,
the clones under drover's `repo.root` for the `drover-ready/` and
`drover-pr/` tags (they land in each clone's `.git`, outside the worktree),
herdr-core's state directory, which holds the socket `hc` talks to
(`$HC_TERMINAL_SOCKET` in any hc terminal names it), and the Herdr app's
config directory, whose socket `agent_io.py` uses to name tabs. The builder's
profile needs the same `repo.root`, since a linked worktree's commits land in
its clone's `.git`. Point the `--add-dir` paths at your own `repo.root` and
those two directories. The Codex reviewer's profile keeps it read-only with
network access; do not add `-s read-only`, which selects the legacy sandbox
instead of the named profile.

A completion tag says `clean` only when required verification and the review
succeeded and no actionable finding remains; unresolved checks and review
failures travel with the tag into the PR body.

Each cycle uses one private temporary directory named for the ticket.
The helper deletes ordinary prompts after submission. Reviewers receive a
short pointer to one shared context file, kept until both reports are collected
and removed with the run at completion. Agent status confirms submission,
not receipt of the full task; the lead checks the actual context reads. A lead
can explicitly retain unresolved evidence for seven days; the next run or an
explicit `prune` removes expired retained directories. Interrupted active runs
require explicit cleanup. Agent session histories remain untouched.

### Codex agents

The standalone `code-review-drover` skill and its `drover_reviewer` and
`drover_review_lens` definitions remain available for explicit use. They are
not used by the ticket chain, which needs no custom Codex agent
definitions.

## Standalone skills

- `drover-ticket`: turn a pasted task into a Jira work item or GitHub issue
  labeled for drover, whichever tracker the machine's drover reads. It adds a
  process label by hand only when the Judge is not mapping tiers and the work
  is clearly trivial.
- `plan-goal`: turn a goal and a repository into a short, ordered set of
  tickets that drover can each finish on the first try. It interviews you,
  shows the order for your approval, then creates GitHub issues, or writes
  Jira tickets for you to paste. `plan-goal/references/ticket-schema.md`
  defines a ticket and the `.planner/` files it keeps in each repository.
  Claude Code only.
- `drover-chief-of-staff`: run beside a `drover run` and drain a backlog:
  merge each PR the review bot passes, label the next independent ticket up
  to `run.max_in_flight`, and restart the daemon on a merge that changes
  drover itself. Typing its name is the go-ahead to merge for that session.
- `create-pr`: write a PR description to `pr-description`'s section contract
  and open the PR ready for review.
- `simplify`: the Codex twin of Claude Code's built-in `simplify`, for reuse,
  simplification, and efficiency cleanups on changed code.
- `clean-rspec-output`: remove warnings and stray output from an RSpec suite
  one fix at a time.
- `show-me`: explain the current topic with a diagram or focused HTML artifact.
- `technical-writing`: the writing standard for docs, PR descriptions, and
  commit messages.
- `tdd-seams`: test-design reference for an orchestrated implementing agent.
