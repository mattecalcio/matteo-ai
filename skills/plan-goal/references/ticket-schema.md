# Agent ticket schema, v1

One ticket is one unit of work Drover can finish on the first try. It carries only what the repo can't tell the agent: why it matters, what's already decided, what done looks like as runnable checks, and what's off limits. How to build it is left to the agent.

The plan file (`.planner/plans/<goal-slug>.json`) is the source of truth. GitHub issues and Jira tickets are renderings of it.

## Fields

| Field | Type | Required | What goes in it | GitHub issue | Jira |
|---|---|---|---|---|---|
| `id` | string, `T1`, `T2`… | yes | Plan-local id, stable across replans | Footer marker `<!-- planner: … ticket=T1 -->` | Label `plan-<goal-slug>` plus the same footer marker in Description |
| `title` | string, under 70 chars | yes | Outcome in plain words, starting with a verb ("Show uploaded route on a map") | Title | Summary |
| `summary` | string, 1 or 2 lines | yes | What you read when approving the order. Not rendered into the body | Not rendered | Not rendered |
| `depends_on` | list of ids | yes, may be empty | Tickets that must merge first | "Blocked by: #12, #13" under **Order** | "is blocked by" issue links |
| `why` | 1 or 2 sentences | yes | What it's for and who notices when it works | **Why** section | Description, "Why" heading |
| `decisions` | list of strings | yes, may be empty | Choices already made that the agent must not reopen | **Decisions** section | Description, "Decisions" heading |
| `done_when` | list of checks (below) | yes, at least 1 | Runnable checks, each with an expected result | **Done when** section | Acceptance Criteria field if your Jira has one, otherwise Description, "Done when" heading |
| `off_limits` | list of strings | yes, may be empty | Files, areas or behaviors not to touch | **Off limits** section | Description, "Off limits" heading |
| `hints` | list of strings | no, empty by default | Only where the playbook says this kind of ticket fails without them. Each hint names the playbook rule that asked for it | **Hints** section | Description, "Hints" heading |
| `labels` | list of strings | no | Tracker labels. The planner adds `planned` and every label in the config's `labels`, such as `repo:<dir>`, which tells Drover which clone to work in. The Drover intake label is never added by the planner (see Open choices) | Labels | Labels |
| `tracker_ref` | string | set after creation | `#14` on GitHub, `GD-14` in Jira | Issue number | Issue key |

### A `done_when` check

```json
{ "type": "http", "run": "GET /routes/1", "expect": "200, page shows \"Total distance\" with a mile value" }
```

| `type` | `run` holds | Example `expect` |
|---|---|---|
| `command` | A shell command run from the repo root | exits 0; output contains "0 failures" |
| `http` | Method and path, with any body or headers | status 302 to /routes/:id |
| `browser` | Steps a person would take, in order | map shows a line; a stats box shows miles and feet of climbing |
| `sql` | A read-only query | one row in routes with points_count > 0 |

Rules for checks: each one can be run by someone who never saw the code; each says what result counts as a pass; no check depends on how the code was written. The verifier adds probes of its own (bad input, empty state) that never appear on the ticket.

### Section format in the body

Headings are fixed, in this order: `## Why`, `## Decisions`, `## Done when`, `## Off limits`, `## Hints`, `## Order`. An empty section keeps its heading with "None." under it, so readers can rely on finding all six. `Done when` renders as a numbered list: `1. **http** \`GET /routes/1\` → expect: 200, page shows "Total distance"`.

## Plan file

`.planner/plans/<goal-slug>.json`, one per goal:

```json
{
  "schema": 1,
  "goal_slug": "gpx-upload-map",
  "goal": "A rider uploads a GPX and sees the route on a map with total distance and climbing.",
  "tracker": "github",
  "status": "draft",
  "created_at": "2026-11-22T15:04:00-06:00",
  "approved_at": null,
  "review_minutes": null,
  "playbook_rules_used": ["general-3", "repo-1"],
  "tickets": [
    {
      "id": "T1",
      "title": "Store an uploaded GPX file against a route",
      "summary": "Adds a Route model and an upload form that saves the file. No parsing yet.",
      "depends_on": [],
      "why": "Every later ticket needs a saved route to read from.",
      "decisions": ["Files go in Active Storage on local disk", "Routes belong to the signed-in user"],
      "done_when": [
        { "type": "browser", "run": "Sign in, open /routes/new, attach test/fixtures/files/short.gpx, submit", "expect": "lands on the new route's page showing the file name" },
        { "type": "sql", "run": "SELECT count(*) FROM active_storage_attachments WHERE record_type = 'Route'", "expect": "1" },
        { "type": "command", "run": "bin/rails test", "expect": "exits 0" }
      ],
      "off_limits": ["config/credentials*", "the authentication generator's files"],
      "hints": [],
      "labels": ["planned"],
      "tracker_ref": null
    }
  ]
}
```

`status` moves `draft` → `approved` → `created`. Issues are created only from an `approved` plan. `review_minutes` is your own rough count of the minutes you spent on the plan, interview included; the planner asks for it when you approve.

## Result record

The verifier, [muster](https://github.com/stitchfix/muster), appends one line to `.planner/results.jsonl` for each verification run, after it writes the verdict file. A ticket verified more than once has one line per run, and its verdict file holds only the latest run. The planner only reads this file.

```json
{"ts":"2026-11-23T10:12:00-06:00","plan":"gpx-upload-map","ticket":"T1","tracker_ref":"#14","branch":"drover/14-store-gpx","commit":"3f1c9a7e52b08d46c1e7a90b2d5f8c3e6a4b1d07","attempts":1,"drover_outcome":"pr_opened","verdict":"pass","failure_type":null,"missing":null,"human_stepped_in":false,"verdict_file":".planner/verdicts/14.json"}
```

| Field | Values |
|---|---|
| `commit` | Full SHA of `HEAD` in the verified checkout when the run began, or null in a clone with no commits. Uncommitted changes are not recorded |
| `attempts` | Number of build attempts, 1 means first try |
| `drover_outcome` | `pr_opened`, `failed`, `gave_up` |
| `verdict` | `pass`, `fail`, `not_run` |
| `failure_type` | `missing_context`, `decision_reopened`, `scope_too_big`, `check_not_runnable`, `agent_error`, or null on a pass |
| `missing` | One line: what the ticket lacked, in the verifier's words |
| `human_stepped_in` | true if you edited the ticket, the code or the verdict |

A first-try pass is `verdict: pass` with `attempts: 1` and `human_stepped_in: false`.

The first-try pass rate is read with two counter-metrics, both taken from the plan files: tickets per goal (the count of `tickets`) and `review_minutes`. A planner that cuts work into tiny pieces can raise the rate and still waste your time. Don't read much into the rate until there are 20 to 30 records in the log.

## Files kept in each repo

| Path | Written by | What it is |
|---|---|---|
| `.planner/config.json` | You, once | Tracker (`github` or `jira`), repo or Jira project key, extra labels |
| `.planner/profile.md` | Planner, from a read-only scan | Stack, how to boot, how to test, where conventions live |
| `.planner/facts.md` | Planner, on your OK | Decisions already made and off-limits areas the code can't show |
| `.planner/playbook.md` | Planner, on your OK | Rules learned from results in this repo |
| `.planner/plans/*.json` | Planner | One plan per goal |
| `.planner/out/<goal-slug>/*.md` | Planner, for `tracker: jira` | One rendered ticket per file, ready to paste into Jira |
| `.planner/verdicts/*.json` | Verifier | One verdict file per ticket, replaced on each run: pass or fail per check, failure type, screenshots, a one-line reason |
| `.planner/results.jsonl` | Verifier | One result record per verification run |
| `~/.claude/planner/playbook.md` | Planner, on your OK | General rules that hold across repos |

Nothing in the planner knows about Rails or bikes. Everything repo-specific lives in these files, so the same command works on a work repo, where they stay with that repo.

## Open choices for you

1. **Drover's intake label.** The planner creates issues without it, because Drover cuts each worktree from the base branch and a blocked ticket started early builds on stale code. You add the label to unblocked tickets yourself. The alternative is that the planner labels tickets with no `depends_on` straight away.
2. **Jira at work.** For now `tracker: jira` writes each rendered ticket to `.planner/out/<goal-slug>/T1.md` for you to paste. A Jira CLI or the Atlassian connector could create them directly later.
