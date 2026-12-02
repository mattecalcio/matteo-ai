---
name: drover-ticket
description: "Turn a pasted task into a Jira work item or GitHub issue labeled for drover to pick up, whichever tracker this machine's drover reads. Invoked only by the user as /drover-ticket."
argument-hint: "the task to turn into a ticket"
---

# drover-ticket

Turn the task the user pasted into **one** ticket that drover will discover on
its next poll: a Jira work item or a GitHub issue, whichever this machine's
drover reads.

Creating the ticket is the entire job. Do not implement the work, do not start
agents or open a Herdr space or Rex session, do not create a branch, and do
not edit any file in the target repo. Reading the repo to ground the wording
is fine.

## What makes a ticket eligible

drover only picks up a ticket that matches its discovery query in
`~/.config/drover/config.toml`. Read that file first — it is the source of
truth, and if it disagrees with anything below, it wins.

`tracker.kind` (or `tracker.kinds`) says where tickets come from. With `kind`
unset, it is Jira, unless the file sets `github.search` and no `jira.jql`.
When both sources are configured and the paste does not say which, ask.

**Jira** (`jira.jql`). As configured at work, a ticket needs all four, in
project `APAI` with work item type `Task`:

| Requirement | Value |
| --- | --- |
| Label | `drover` |
| Label | exactly one `repo:<dir>` |
| Status | `To Do` |
| Assignee | the current user (`@me`) |

**GitHub** (`github.search`, `github.label`, `github.claim_label`). An issue
needs all four:

| Requirement | Value |
| --- | --- |
| Label | `github.label`, `drover` by default |
| Label | exactly one `repo:<dir>` |
| State | open, and not carrying `github.claim_label` |
| Reach | matched by `github.search`. The default `author:@me` means you must be the one who creates it, which `gh issue create` does |

**The process label.** A ticket label mapped in `[herdr.label_skills]` (such
as `process:light`, or a tier label like `mechanical` that the Judge latches)
runs a different process. Who sets it depends on the
config:

- If `[judge.tiers]` maps any tier to a label, add no process label. The
  Judge reads the ticket at discovery and latches one. A label set here would
  override that judgment, and since the choice is latched at discovery, a
  wrong one cannot be undone by editing labels later.
- If `[judge.tiers]` maps nothing, the Judge decides nothing, and a label is
  the only way to the light process. Add the mapped label only when the work
  is clearly trivial: one narrow change with an obvious shape. When in doubt,
  leave it off; the full process on a small ticket costs time, and the light
  process on a large one skips its review.

Two traps worth knowing before you write the command:

- **More than one `repo:` label parks the ticket.** drover refuses to guess
  which clone the work belongs in. One paste that spans two repos is two
  tickets, not one ticket with two labels — say so and ask which to create.
- **`repo:<dir>` names a directory, not a GitHub repo.** It must resolve to an
  existing directory under `repo.root` from the config. `repo:my-service` means
  `<repo.root>/my-service`. Verify the directory exists before creating the
  ticket; a label naming a missing clone parks the ticket on the first tick.

## Steps

**1. Check auth.** `acli jira auth status`. If it fails, tell the user to run
`acli jira auth login --web` and stop — do not try to work around it.

**2. Resolve the repo.** Infer it from the working directory: if the cwd is
inside a clone under `repo.root`, that clone's directory name is the label.
Confirm the directory exists. If the cwd is outside `repo.root`, or the paste
clearly names a different repo, or the paste spans several, ask which one.

**3. Shape the ticket.** Write a summary and a description from the paste.

- Summary: one line, imperative, specific enough to recognize in a list
  ("Restore herdr focus after teardown", not "Fix focus bug").
- Description: what the change is, and acceptance criteria the coding agent can
  check itself. This text is the agent's whole brief — it will not have the
  conversation you just had.
- Make the finish condition observable. State the behavior that must change, the
  concrete check that proves it changed, and any nearby behavior that must stay
  unchanged. Name any gap that prevents an honest check.
- Keep the finish condition implementation-neutral. "Running `drover history
  T-1` shows both transitions" is a check. "Add a method named
  `fetchTransitions`" prescribes the solution.
- **Use only facts from the paste** (plus anything you read in the repo). Do not
  invent file names, endpoints, ticket numbers, or acceptance criteria the user
  never implied. Where the paste leaves a real gap, name the gap in the
  description rather than filling it in.
- For Jira, write the description as Atlassian Document Format (ADF) JSON,
  using the structure below. Use real headings and list nodes so Jira renders
  the brief clearly; do not put Markdown or Jira wiki markup into plain-text
  paragraphs.
- For GitHub, write the body as Markdown with the same two headings, `##
  Change` and `## Acceptance criteria`, the criteria as a task list (`- [ ]`).

### Description formatting (Jira)

Use a root object with `"type": "doc"`, `"version": 1`, and a `content` array.
Organize the brief under level-2 headings such as "Change" and "Acceptance
criteria"; add context or gaps only when relevant. Keep short tickets short.

- Headings: `heading` nodes with `attrs: {"level": 2}`.
- Prose: `paragraph` nodes containing `text` nodes.
- Bullets: `bulletList` containing `listItem` nodes, each containing a paragraph.
- Inline commands and paths: text with `marks: [{"type": "code"}]`.
- Emphasis: text with `marks: [{"type": "strong"}]`; links use a `link` mark
  with `attrs: {"href": "<URL>"}`.
- Multiline code: `codeBlock` nodes containing text, without Markdown fences.

Minimal shape (replace the example text with the actual brief):

```json
{
  "type": "doc",
  "version": 1,
  "content": [
    {"type": "heading", "attrs": {"level": 2}, "content": [
      {"type": "text", "text": "Change"}
    ]},
    {"type": "paragraph", "content": [
      {"type": "text", "text": "Describe the requested behavior."}
    ]},
    {"type": "heading", "attrs": {"level": 2}, "content": [
      {"type": "text", "text": "Acceptance criteria"}
    ]},
    {"type": "bulletList", "content": [
      {"type": "listItem", "content": [
        {"type": "paragraph", "content": [
          {"type": "text", "text": "State an observable check."}
        ]}
      ]}
    ]}
  ]
}
```

See Atlassian's [ADF reference](https://developer.atlassian.com/cloud/jira/platform/apis/document/structure/)
for node details and the [CLI create reference](https://developer.atlassian.com/cloud/acli/reference/commands/jira-workitem-create/)
for `--description-file` support.

**4. Set the labels.** The intended labels are `drover`, `repo:<dir>`, and a
process label only under the second rule above. When the Judge is deciding,
it reads the summary and description you wrote in step 3 to decide how much
design judgment the work needs, so a clear change and an observable finish
condition are what earn a small task the lighter process.

**5. Preview only when something is missing.** Create straight away when the
repo is unambiguous and the paste supports real acceptance criteria. Stop and
confirm first when any of these hold:

- the repo could not be inferred, or the paste implies more than one
- the paste is too vague to write acceptance criteria from
- the paste reads like several separate tickets
- the work sounds destructive, or wider than one PR

**6. Create it.** The Jira path follows; the GitHub path is its own section
below and replaces steps 6 and 7. Write the ADF object to a temporary `.json` file using a JSON
serializer or a quoted heredoc so quotes, backticks, and shell expressions in
the brief survive literally. Parse it locally to check valid JSON and confirm
the root is an ADF document before submitting. The file contains the document
object itself, not a JSON string or an issue payload with a `description` field.
`--description-file` accepts ADF directly; `--json` controls output only.

```sh
acli jira workitem create \
  --project APAI \
  --type Task \
  --summary "<summary>" \
  --description-file <description.adf.json> \
  --label "<intended labels>" \
  --assignee @me \
  --json
```

**7. Confirm the status and labels.** A new work item normally lands in `To Do`,
but the JQL matches nothing else, so verify rather than assume. Also confirm the
returned labels are exactly the intended set:

```sh
acli jira workitem search --jql "key = <KEY>" --fields "key,status,labels" --json
```

If the status is anything else, move it:
`acli jira workitem transition --key <KEY> --status "To Do" --yes`.
If the labels differ, repair this ticket in place as described under Re-runs.

Also read back the saved description:

```sh
acli jira workitem view <KEY> --fields description --json
```

Confirm it contains the intended text and structural ADF nodes, especially
`heading` and `bulletList`, rather than literal JSON or markup in a paragraph.
If this CLI version returns flattened text, inspect the ticket in Jira before
claiming formatting is verified. If formatting is wrong, correct the ADF and
edit this same ticket once, then read it back again:

```sh
acli jira workitem edit --key <KEY> --description-file <description.adf.json> --yes
```

If it still fails or cannot be verified, report the key and the specific gap;
do not create a replacement or silently fall back to unformatted text.

**8. Report.** Print the key or issue number, its URL
(`<jira.base_url>/browse/<KEY>` for Jira), and the labels as created. Then give one
line on what happens next: a running `drover run` picks it up within
`run.poll_interval`, subject to `run.max_in_flight`. If no `drover run` is up,
say so — the ticket just sits there.

## GitHub issues

Steps 1 to 5 apply, with `gh auth status` as the auth check. Then:

**Choose the repository.** Use the GitHub repository of the clone the ticket
routes to: `gh repo view --json nameWithOwner -q .nameWithOwner`, run inside
`<repo.root>/<dir>`. An issue may live in a different repository from its
`repo:` clone when the user says so; `github.search` must still reach it.

**Make sure the labels exist.** `gh issue create` fails on a label the
repository does not have. List them with `gh label list -R <owner/repo>` and
create a missing `repo:<dir>` label:

```sh
gh label create "repo:<dir>" -R <owner/repo> --description "drover routing: implement in <repo.root>/<dir>" --color BFD4F2
```

Do not create the claim label; drover does that when it claims.

**Create it** from a body file, so backticks and `$` survive the shell:

```sh
gh issue create -R <owner/repo> --title "<summary>" --body-file <body.md> \
  --label drover --label "repo:<dir>"
```

**Confirm** the issue is open, yours, and carries exactly the intended labels:

```sh
gh issue view <number> -R <owner/repo> --json state,author,labels,url
```

Fix a wrong label in place with `gh issue edit <number> --add-label` or
`--remove-label`. Do not create a replacement issue.

## Several dependent tickets

When the user confirms that a paste is a series of steps that build on each
other, create one ticket per step and hold all but the first back:

- Title each `[n/N] <summary>`, and say in the first line of the body which
  step it comes after.
- Give only the first step the `drover` label. Create the others with their
  `repo:` label and without `drover`, so they wait.
- Tell the user to label each next step when its predecessor merges. Drover
  cuts every worktree from the base branch on origin, so a step started
  before its predecessor merged is built on code that lacks it.

Steps that do not depend on each other need none of this; label them all.

## Re-runs

If the create succeeded but a later step failed, do **not** create a second
work item. Search for the key you already have and fix that ticket in place —
transition the status, or correct the labels with:

```sh
acli jira workitem edit --key <KEY> --labels "<intended labels>" --yes
```

Pass the complete intended label set rather than just the missing one, and use
`--remove-labels` to drop a wrong `repo:` label — a ticket carrying two of them
is parked, not picked up. Duplicate tickets mean two agents on one task.
