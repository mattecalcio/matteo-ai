---
name: Agent ticket
about: One unit of work for Drover, written by the planner (or by hand in the same shape)
title: ""
labels: ["planned"]
assignees: ""
---

<!--
Copy to .github/ISSUE_TEMPLATE/agent-ticket.md in the repo.

The planner fills this in from .planner/plans/<goal>.json, which is the source of truth.
Keep the six headings exactly as written: Drover, the verifier and the planner find
sections by heading. An empty section stays, with "None." under it.

A ticket says only what the repo can't tell the agent. Say what must be true when it's
done, not how to build it.
-->

## Why

<!-- 1 or 2 sentences: what this is for and who notices when it works. -->

## Decisions

<!-- Choices already made that the agent must not reopen. One per line. "None." if none. -->
-

## Done when

<!--
Runnable checks, each with its expected result. Types: command, http, browser, sql.
The verifier runs every one of these against the running app, plus probes of its own
that this ticket never shows.
-->
1. **command** `…` → expect: …
2. **http** `GET /…` → expect: …
3. **browser** steps: … → expect: …
4. **sql** `SELECT …` → expect: …

## Off limits

<!-- Files, areas or behaviors not to touch. "None." if none. -->
-

## Hints

<!-- Empty by default. Filled only where the playbook says this kind of ticket fails without them. -->
None.

## Order

<!-- Filled by the planner. Drover cuts each worktree from the base branch, so start this only after the tickets it's blocked by have merged. -->
- Blocked by: none
- Plan: `<goal-slug>` · ticket `T1`

<!-- planner: plan=<goal-slug> ticket=T1 schema=1 -->
