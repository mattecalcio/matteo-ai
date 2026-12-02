---
name: clean-rspec-output
description: "Remove unexpected warnings, deprecations, and stray output from a passing Rails RSpec suite. Use when the user asks to investigate or clean up noisy test output."
---

# Clean up unexpected RSpec output

Remove unexpected output while preserving test coverage. Finish with a clean
full-suite run, except for patterns the user explicitly asked you to ignore.
Keep one fix per commit so each can be reviewed independently.

## Establish the working context

Use the branch the user specified or the current task branch. If neither is
established, create a branch for this cleanup from the current checkout using
the repository's naming convention. Ask only when choosing a checkout or branch
would risk unrelated work or conflict with the user's instructions. Preserve
unrelated changes.

Record any user-specified output patterns to ignore. Do not invent exclusions.
Use the available task-tracking, file-reading, and search tools. Keep a list of
identified issues, their reproduction commands, and verification results.

## Preserve coverage

A cleanup may change how a test runs, but must preserve what it covers:

- Keep assertions, matchers, and expected values.
- Keep exercised branches, locales, roles, and data variations.
- Preserve the setup data that drives those scenarios. If incomplete data
  causes the noise, repair that data without changing the expected result.

Update deprecated APIs only when assertion semantics remain equivalent.
Remove stray debugging calls only when the test does not depend on them.
When required test behavior produces noise, fix the application, helper, or
configuration that emits it. Do not remove the scenario to silence it.

## Capture and locate the output

Capture a baseline full-suite run in the default progress format:

```bash
set -o pipefail
bundle exec rspec 2>&1 | tee tmp/rspec-output.log
```

Wait for it to finish and check the exit status. This workflow cleans output
from passing tests. If the suite fails, resolve failures within the requested
scope or report unrelated failures before claiming a clean baseline.

Scan the progress log for distinct unexpected output and group it by likely
cause. Use source searches, warning backtraces, and existing logs to locate the
emitter. Search distinctive prefixes or anchored lines, such as `^true$`, to
avoid matching test descriptions.

If the source test remains unclear, capture documentation-format output for
the relevant file or directory. Run the full suite in documentation format only
when a narrower run cannot locate the source:

```bash
set -o pipefail
bundle exec rspec spec/path/to/spec.rb --format documentation 2>&1 | tee tmp/rspec-output-doc.log
```

Use documentation output to locate noise already identified in the progress
log. Check nearby test descriptions and setup hooks. Output during boot may
come from helpers or initializers.

Run suites sequentially: they share a test database. Wait for each capture to
finish before editing code or starting another run. If a tool yields while a
command runs, continue monitoring until it completes.

## Fix each cause

1. **Establish a reproducible baseline.** Start with the nearest example:

   ```bash
   bundle exec rspec spec/path/to/spec.rb:LINE
   ```

   If the noise does not appear, widen to the file, directory, or relevant
   ordered set of examples. Preserve the seed and order when they matter.
   Prefer the smallest reliable command. If only the full suite reproduces
   the noise, use it as the baseline and verification command and record the
   cost and order dependence. Do not stop solely because the reproduction
   needs the full suite. If reproduction remains unreliable, report that
   issue as unresolved and continue with other reproducible issues.

2. **Fix the emitter.** Resolve warnings and deprecations at their source.
   Prefer updating the caller to suppressing third-party output. When
   suppression is necessary, scope it narrowly to the test environment and
   explain it in the report. Remove stray `puts`, `p`, `pp`, and logger calls
   when they are debugging leftovers. Leave intentional CLI, generator, or
   task output intact and flag it. If a test asserts logger output, retain an
   equivalent assertion while preventing the output from leaking.

3. **Verify and simplify.** Rerun the reproduction command and confirm the
   tests pass and the noise is gone. Apply the current agent's `simplify`
   skill to the fix if available, or inspect it for unnecessary complexity.
   Keep that pass within the fix and the coverage constraints above. If the
   pass changes code, rerun the affected check.

4. **Commit the fix.** Confirm the diff preserves assertions and scenarios,
   stage only the files belonging to this fix, and commit on the established
   branch. Record the command and result, mark the issue resolved, and proceed
   to the next issue without asking for confirmation.

## Final verification and report

After all reproducible issues are fixed, run the full suite in progress format.
Confirm it passes without unexpected output beyond the user's exclusions.
Investigate any newly exposed noise using the same reproduction loop.

Report the fixes and commits, final verification result, exclusions,
suppressions, and unresolved issues. Do not describe the suite as clean if
unexpected output remains or the final run failed or could not complete.

## Commit messages

Follow the user's format when specified. Otherwise use a concise title,
then a paragraph beginning with `Before,` that describes the previous behavior
and its cause. Follow it with `Now,` and the resulting behavior. Explain the
problem and effect rather than narrating the diff.

## Scope

Work with existing tests. Do not add new tests, rewrite the suite for speed or
structure, or reduce coverage to make output disappear.
