---
name: review-pass
description: "Run the independent reviewers this machine's roster names, with full ticket context, in one reviewers tab of the ticket's Herdr space or Rex session. Return every report verbatim. Invoke only from ticket-lead's review step, when the roster's review is panes."
argument-hint: "<fixed point>"
---

Run the review pass. A cycle has one. The caller supplies the fixed point, full
ticket, optional scope note, ticket key, absolute `TICKET_AGENT_IO` helper
path, and `TICKET_RUN_DIR`. Return every report without findings
or judgments of your own. The caller owns synthesis and the revision decision.

Start, prompt, collect, and inspect agents only through the helper, which
drives hc or Rex for you. Read the agent I/O reference
bundled with the caller's `ticket-lead` skill. The helper path is
resolved from that skill's location, never from the ticket checkout. Every reviewer
receives the same full ticket, scope, and immutable committed range. Each starts
fresh, without the builder's transcript, verification notes, or another
reviewer's report. A Codex reviewer reviews directly from the supplied
context; do not substitute a context-free `codex review` command.

1. Resolve the fixed point and `HEAD` to commit SHAs before starting any
   reviewer. Use those same SHAs in every message. Read the reviewers from
   `python3 "$TICKET_AGENT_IO" roster`: each has a `suffix` (`rx`, `rc`, ...)
   and a `kind`. A roster the helper refuses, or one whose `review` is not
   `panes`, is a review failure to return to the caller, never a reason to
   pick reviewers yourself.

2. Start a fresh agent for each roster reviewer. The helper puts every
   reviewer in this ticket's one `reviewers` tab and names each after the
   ticket key and its suffix, skipping names an earlier agent holds, so a
   reviewer is never reused:

   ```sh
   python3 "$TICKET_AGENT_IO" start-role <ticket key> reviewer:<suffix>
   ```

   Use the `agent` each start prints as that reviewer's name.

   The roster carries each reviewer's launch command, including the
   restrictions that keep it from editing: a read-only permission profile for
   Codex, denied edit tools for Claude. Each start returns once its agent
   reports idle; a start without `"ready": true` is a failed review for that
   reviewer until you have read why with `collect <name>`.

3. Write one shared `review-context.txt` directly inside `TICKET_RUN_DIR`.
   Put this opening and the shared context below in it in full: "Review the committed range
   below for actionable bugs, regressions, repository-standard violations,
   and conformance to the full ticket. Perform the review yourself using the
   code and supplied context."

   Shared context:

   ```text
   Committed range: <base SHA>..<head SHA>
   Ticket: <full ticket supplied by the caller>
   Scope: <caller scope note, or the committed range above>
   Read the repository's contributor instructions (CLAUDE.md, AGENTS.md, or
   CONTRIBUTING.md) first. Check both code correctness and conformance to the
   ticket. Do not seek the builder's transcript, verification notes, or another
   reviewer's report.
   Review directly in this agent. Do not invoke another review skill, run
   codex review, or delegate to subagents. No pull request is needed.
   Do not edit repository files, commit, post comments, or use --comment or --fix.
   To prove a finding by running it, a throwaway probe is welcome: keep scratch files outside the checkout, and when a probe must sit in a package to run, delete it after the run and confirm git status --porcelain is clean before your final message.
   Before reporting a finding, try to refute it from the code: the line that
   makes it wrong, the type or guard that makes it impossible. Drop what you
   refute. A standards finding quotes the rule from the contributor
   instructions; if you cannot quote it, it is not one. Not findings: anything
   a compiler, formatter, or linter catches; a defect on lines the range did
   not touch; a reword or rename that trades one valid form for another.
   Your final message is the report, in three sections:
     Actionable - defects worth a revision. Each: what is wrong, file:line,
       the evidence (failing input, quoted rule), and how you checked it.
     Carried - real but minor, or plausible but unverified. One line each,
       with why it did not clear the bar. Do not drop these silently.
     Spec - requirements missing or partial, behaviour nobody asked for, and
       requirements implemented wrongly, quoting the ticket line for each.
   Write "none" under a section that has nothing. Name any review failure or
   unverified boundary explicitly. The caller revises once, so every
   Actionable finding costs a full implement-and-verify round.
   ```

   Include any required reference text in this file rather than pointing into
   neighboring run files. Keep it unchanged until all reviewers have finished.
   Send it to every reviewer before waiting for any:

   ```sh
   python3 "$TICKET_AGENT_IO" send <name> "$TICKET_RUN_DIR/review-context.txt" --context
   ```

   The helper sends a short pointer and retains the full context for both
   reviewers. Do not paste the full context into terminal input. Save the
   returned context path, byte/line counts, and SHA-256 for receipt checks.
   Follow the agent I/O reference for uncertain delivery.

4. Collect each reviewer in turn with
   `python3 "$TICKET_AGENT_IO" collect <name>`, repeating while any is
   working. Inspect state and transcript even when the helper returns zero;
   command success is not review completion. Follow the
   agent I/O reference for blockers, failed reads, and truncation recovery.
   Verify that every reviewer read the designated context through its final
   line, continuing bounded reads when output is truncated. Check actual
   read results in its transcript, not just its acknowledgment or hash.
   Each report must identify the context file, SHA-256, and reviewed base/head
   SHAs; match them to the sent context and fixed range. Use native session
   records when the terminal excerpt omits the reads. Missing or incomplete
   context receipt is a review failure, never a clean review. The pointer
   authorizes only that context file, not sibling reports or builder evidence.
   A failed review or absent completed report is never clean.
   Return every complete report verbatim, labeled by kind and suffix, with
   its agent name. Do not merge or reinterpret the reports.

Put any recovered report in `TICKET_RUN_DIR`. Keep the shared context until
every dependent reviewer has finished and its complete report is collected.
The caller owns cleanup after synthesis; the existing run cleanup removes
the context too. Do not create separate context directories or remove the
run directory while the caller or a reviewer still needs it.

Leave every reviewer running as the review record. Drover's
post-merge cleanup removes the workspace.
