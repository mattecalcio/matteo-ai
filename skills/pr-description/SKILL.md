---
name: pr-description
description: "Write the pull request description for the current branch and leave it where the invoking prompt asked. Does not push, open a PR, or add labels."
when_to_use: "Only when the prompt in front of you asks for the PR description - drover asks at the end of a ticket cycle. Never on your own reading that a branch looks ready: the tag is force-written, so an early description of a diff that was still growing is what lands in the PR."
argument-hint: "<optional: the git tag to leave the description in>"
# No `disable-model-invocation` here: adding it
# breaks this one: drover names it mid-prompt rather than submitting it, and a
# skill named in prose is text the agent can only act on through the model
# invocation that flag forbids. `when_to_use` carries the timing that flag used to
# enforce, and is now the only thing keeping this skill from firing on a model's
# own read that a branch looks done.
---

You are writing the PR description for the work on the current branch. You are not opening the PR — whatever invoked you does that.

The reader is a person reviewing the PR. They have not read the ticket, the code, or this conversation. Write so they understand it on the first read, and say each fact once.

1. Read the change. Run `git diff <base>...HEAD`, where `<base>` is the branch this one came from. Drover's ticket prompt names it ("on branch … from origin/<base>"), and that prompt is earlier in this conversation; use it. With no base named anywhere, use the remote's default branch (`git symbolic-ref --short refs/remotes/origin/HEAD`), not an assumed `origin/main`. Add `git log <base>...HEAD --oneline` when the diff is large enough that the commit history helps.

2. Collect verification from the invoking prompt and the existing transcript.
Do not rerun checks in this description-writing step. Use only commands,
results, behavior-level proof, and limitations that were actually observed.

Drover invokes this step in the lead's existing conversation after either
`ticket-lead` or `ticket-lead-light` finishes. For a full run, carry forward
the recorded build and suite results, independent behavior checks, specialized
verification, and remaining gaps after any revision. For a light run, report
the proportional checks that ran and meaningful omissions; do not imply a
full suite or pre-PR review occurred. An unnecessary full suite is not a
failed check. A completion tag saying `clean` does not establish which checks ran.
Do not start tests, reviews, or implementation work to fill the template.

3. Draft the description in this order:

   ```markdown
   ## Summary
   <what was wrong or missing, and what the app does now, in one to three sentences>

   ## Review focus
   - <a choice, risk, or follow-up the reviewer has to weigh>

   ## Verification
   - <what was checked, and what it showed>
   - **Not run:** <a check that could not run, and what that leaves unproven>
   ```

   Keep `## Summary` and `## Verification`. Include `## Review focus` only
   when there is a real decision or consequence for the human to assess. It
   is not another review pass or a list of agent findings. Omit it rather
   than inventing concerns or writing "None."

   **Summary** explains the final change, not the implementation history.
   Say what a person using or running the app sees now. Add up to three flat
   bullets for distinct changes only when they add information. A brief
   before/after comparison can replace the opening prose when it makes the
   behavior clearer. Mention deliberate exclusions only when they explain
   the scope; do not invent them.

   **Verification** uses the evidence collected in step 2. Spend its bullets
   on what the reviewer can't see for themselves:

   - When the ticket lists its own checks and they all passed, say so in one
     line. Do not list them.
   - Leave out a pass that CI shows on the PR, such as lint or the test
     suite.
   - Keep behavior you watched that no test covers.
   - Start anything that failed with `**Failed:**` and anything that was not
     run with `**Not run:**`, and say what it leaves unproven.

   Do not equate a build or suite pass with proof of an untested
   integration, or label the whole change "verified" because some checks
   passed.

   **Say each fact once.** A fact goes in the first section it fits: a
   decision the reviewer weighs in Review focus, a check in Verification.
   Before you finish, read the description top to bottom and delete any
   sentence that repeats an earlier one.

   Drover's prompt says what it adds below your description. When that list
   includes `## Agent review notes`, drover prints the completion tag's list
   there, so leave those items out of the description. When it does not, the
   description is the only place they appear: give each item on the tag's
   list one bullet, in Review focus for a decision or a finding, and in
   Verification for a check that failed or was not run.

   **Write in the plainest words that are still exact.**

   - Use short sentences and everyday words. Write "not tested", not
     "unverified boundary". Write "needs sudo once on each machine", not
     "a root step".
   - Say what happens and to whom: "Uploading a file that isn't a GPX shows
     an error and saves nothing."
   - The first time you use a term the reviewer may not know, explain it in
     a few words, or leave it out.
   - Name a file, a command, or a setting only when the reviewer has to
     open, run, or change it. When you name one, use its real name.
     Otherwise say what it does.
   - Describe the change, not the process that made it. Leave out the
     builder, the lead, review rounds, seams, and cycles.

   Keep paragraphs to one or two sentences and lists flat, with one idea
   per bullet. Use bold labels sparingly to help a reader distinguish
   results or consequences. Avoid file inventories, empty checklists,
   generic risk ratings, and agent work diaries.

   Use only as many words as the change needs. Aim for 60–150 words for
   ordinary changes; shorter is fine. Never exceed 300 words. Keep
   necessary evidence and limitations visible rather than hiding them in
   collapsed sections.

   No Mermaid, diagrams, visual-decision reports, or decorative code blocks.
   Do not invoke `show-me` for this description. Explain relevant control
   flow or boundaries with a short sentence.

4. Load the `technical-writing` skill and apply it to the draft (in Claude
Code, the Skill tool with the exact name `technical-writing`; in Codex,
`$technical-writing`). Tag only after this pass. If the skill cannot be
loaded, say so in your report and continue with the draft. Then recheck the
edited draft against the diff and evidence: restore any command, result,
limitation, or required section the pass removed, and remove any fact it
introduced or repeated.

5. Leave out what the caller adds: no title, no ticket link, no `Closes`
reference, no section for review findings, and no footer about who opened the
PR. Drover wraps your description in those, and a second copy of them reads as
a mistake rather than as emphasis.

6. Leave the description where you were asked to.

   - **A git tag**, when the prompt that invoked you names one (or gives one as
     an argument). Write the description to a file outside the checkout, since
     one inside it blocks drover's cleanup of the worktree, and tag from it:

     ```sh
     git tag -f -a <the tag you were given> --cleanup=verbatim -F <file>
     ```

     `-f` replaces the tag on a second run, and `--cleanup=verbatim` keeps the
     `##` headings that git's default cleanup deletes as comments.

   - **Your reply**, when no tag was named. Print the description and stop.

7. Do not push, run `gh pr create`, add labels, edit an existing PR, or commit;
the description is not part of the change. Drover opens the PR, and a PR
opened here lacks the closing reference and reviewer note drover adds.

Report the tag you wrote, or the description when there was no tag. Nothing else.
