# Starting a ticket cycle

Both leads start here. Your lead skill names the implementation skill and
anything to add to the builder's message.

## Setup

Read [agent I/O](agent-io.md). Set `TICKET_AGENT_IO` to the helper it
describes, create `TICKET_RUN_DIR`, and read the roster once with
`python3 "$TICKET_AGENT_IO" roster`. Keep its answer for the whole cycle. A
roster the helper refuses is a blocker to report, never a reason to guess.

## The task

Drover's prompt carries the summary, a `Ticket:` URL, and a description it
truncates at 4000 characters. It never carries the ticket's comments, which is
where clarifications and scope changes land. Read the ticket in full from its
source and take that as the task:

- GitHub issue: `gh issue view <number> --repo <owner/repo> --json
  title,body,comments`. Not `--comments`, which prints nothing at all for an
  issue with no comments.
- Jira: `acli jira workitem view <KEY> --fields 'summary,description,comment'
  --json`. The default fields leave out comments.

With no URL or key, the invocation text is the task. Every later step hands
this on as the spec, so keep it whole.

## The checkout

Verify you are on the branch and in the checkout drover's prompt names. You run
in this ticket's Herdr space (`$HC_TERMINAL_ID`) or Rex session
(`$REX_SESSION`), and every agent the helper starts joins it. Do not rename
the Rex session: drover finds it by the label it launched with until it has
recorded the session's ID.

## The builder

The roster's `builder.mode` says who implements.

**`pane`.** Start the builder agent:

```sh
python3 "$TICKET_AGENT_IO" start-role <ticket key> builder
```

It names the agent after the ticket (`GH-34` becomes `gh-34w`, or the next
free `gh-34w2` when an earlier run's builder holds the name), opens the
`builder` tab, and returns once the agent is idle. Use the `agent` it prints as
the builder's name from then on. Without `"ready": true`, read the agent with
`collect <name>` and report a blocker rather than sending into it.

Write the builder's message to a file in `TICKET_RUN_DIR` and send it with
`python3 "$TICKET_AGENT_IO" send <name> <file>`. Open it with the
implementation skill in the form the roster's `builder.kind` invokes skills:

- `claude`: `/<skill>`, then "Call the Skill tool with the exact name
  `<skill>` and follow it." A pasted slash command does not dispatch by
  itself, so keep that sentence. Name any companion skill the same way.
- `codex`: `$<skill>`, and `$<companion>` for a companion skill.

Then give the full task, tell it to proceed without asking for confirmation,
and add what your lead skill asks for. The implementation skill owns testing,
evidence, and commits.

**`in-lead`.** There is no builder agent: you are the builder. Load the
implementation skill yourself and follow it in this session. Wherever the
cycle says to send a change to the builder, make it yourself. Your
verification still reads the work as a reviewer would: the diff, the checks'
real output, and the behavior proof, rather than your memory of writing it.
