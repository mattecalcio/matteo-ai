---
name: tdd-seams
description: Choose practical public behavior seams and trustworthy test shapes for an implementation workflow that already owns red-green execution and evidence. Use with implement-no-review or another orchestrated worker, not as a standalone implementation workflow.
---

# TDD seams

Decide what is worth putting through red-green. The calling workflow owns the
commands, implementation, evidence, broader verification, and commit.

## Treat the task as the agreement

Use the ticket or spec as approval to select practical seams. State the seams
before editing and proceed without asking the user to confirm them. Ask only
when the intended behavior is missing or contradictory enough that no expected
result can be chosen.

## Choose practical public seams

A seam is a public boundary where a caller can observe the requested behavior
without reaching into implementation details. Prefer an existing test level and
pattern close to the changed behavior.

Choose a seam when all of these are true:

- The requested behavior is observable through a public interface.
- A focused check can fail for the missing or broken behavior.
- The expected result comes from the task, a worked example, or another source
  independent of the implementation.
- The setup and runtime cost are proportional to the change.

For a bug, choose the smallest regression that reproduces the defect and fails
for the intended reason. For a feature, choose the smallest absent behavior and
build one vertical slice at a time.

When a useful failing check would require a new harness, brittle internal mocks,
slow end-to-end infrastructure, production-only state, vague reproduction, or
large unrelated fixture churn, record why the seam is impractical and name the
closest executable substitute proof. Prefer that proof over a test that would
be deleted after the change.

## Keep tests trustworthy

- Test behavior through public interfaces. A refactor that preserves behavior
  should preserve the test.
- Keep expected values independent. Do not recompute them with the same logic
  as the implementation.
- Preserve existing assertions and coverage unless the requested behavior
  explicitly changes them.
- Prefer real internal collaborators. Mock system boundaries such as external
  services, time, randomness, or the filesystem when isolation is necessary.
- Follow the repository's existing test location, naming, and fixture patterns.
- Keep each seam focused on the requested behavior and avoid unrelated coverage
  expansion.

The selection is complete when every requested behavior has either a practical
public seam or a stated reason and substitute proof, and every chosen seam names
the observable result that its test will establish.
