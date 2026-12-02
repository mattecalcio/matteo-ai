---
name: create-pr
description: "Write a description and open a GitHub PR when the user asks to create or submit one. Not for branch summaries or description-only requests."
model: sonnet
metadata:
  owner: omniclient
  tags: eng, github, git, pull-request, code-review, collaboration, cli, automation, workflow
---

# Pull Request Creation

Use this workflow only when opening a PR is part of the user's request.
For a description-only request, use `pr-description`. For a branch summary,
answer the request without pushing or opening a PR.

## Step 1: Find the base

Use the branch this one came from. When nothing says otherwise, that is the
remote's default branch, which is not always `main`:

```bash
git symbolic-ref --short refs/remotes/origin/HEAD
```

That prints a remote-tracking name such as `origin/main`. Diff against it as
printed. `gh` wants the branch name alone, so step 3 drops the `origin/`
prefix.

## Step 2: Write the description

Follow the `pr-description` skill, steps 1 to 5, and take the description as
text rather than writing it to a tag. Read that skill; do not reproduce its
format from memory. It gives every PR the same sections (`## Summary`, an
optional `## Review focus`, `## Verification`), written in plain words for a
person reviewing the PR, with each fact said once.

Two things differ from a description drover wraps:

- Add what drover would have added. If the work came from an issue, end the
  body with `Closes <issue URL>`.
- Verification lists only checks you actually ran in this conversation. If
  you ran none, run the repository's documented build and test commands
  before writing the section, or say plainly that nothing was run.

## Step 3: Create the PR

Push the branch if needed:
```bash
git push -u origin HEAD
```

Create the PR ready for review. Use draft mode only if the user explicitly
requests it. `--base` takes the branch name as GitHub knows it (`main`, not
`origin/main`). Pass the body from a file, so backticks and `$` in the
description survive the shell:
```bash
f=$(mktemp) && cat > "$f" <<'EOF'
<description here>
EOF
gh pr create --base <base, without origin/> --title "<concise imperative title>" --body-file "$f" && rm -f "$f"
```

No need to get confirmation on the title or description, we trust you.

Share the PR URL with the user after creation.
