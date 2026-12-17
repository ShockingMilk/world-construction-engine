# WCE Development Conversation Continuity Guide

## Purpose

This guide establishes a consistent process for continuing World
Construction Engine (WCE) development across separate ChatGPT
conversations.

It is designed to prevent loss of architectural context when a
conversation reaches its context-window limit or when development
moves to another milestone.

The repository, not the conversation, is the authoritative project
record.

## Authoritative Sources

Use the following sources in order of authority:

1. Current committed source code and tests.
2. Accepted architecture decision records.
3. Current architecture documentation.
4. `docs/development/project-status.md`.
5. `ShockingMilk/project-foundation`.
6. Conversation history and automatically generated summaries.

If two sources disagree, do not silently choose one.

Identify the discrepancy, inspect the current implementation, and
determine whether documentation or code needs correction.

A conversation summary must never override verified repository state.

## Starting a New Conversation

Every new WCE development conversation should begin with:

1. The current project status.
2. The active milestone.
3. The intended task for that conversation.
4. The relevant source files and tests.
5. Any unresolved design decisions.

The assistant should inspect the current repository before proposing
implementation changes.

Do not assume that a file, method, test, or architecture decision
remains unchanged merely because it appeared in an earlier conversation.

## Required Initial Review

At the beginning of a new development conversation, review:

### Project foundation

- `ShockingMilk/project-foundation`
- Applicable repository organization and engineering standards.
- Project-specific development requirements.

### WCE status

- `docs/development/project-status.md`
- This continuation guide.
- Relevant architecture decision records.

### Relevant architecture

Read the architecture documents that directly relate to the active
task.

Examples:

- Application service changes:
  `docs/architecture/application-services.md`

- Artifact lifecycle changes:
  `docs/architecture/artifact-lifecycle.md`

- Plan reconciliation:
  `docs/architecture/blueprint-reconciliation.md`

- Construction orchestration:
  `docs/architecture/construction-management.md`

- Plan execution:
  `docs/architecture/plan-execution.md`

- Project transfer:
  `docs/architecture/project-transfer.md`

Do not reread every architecture document in full for every small
task. Review the relevant material and inspect additional documents
when dependencies require it.

### Source and tests

Inspect:

- The actual implementation.
- Relevant models and interfaces.
- Existing tests.
- Database migrations and persistence behavior.
- Configuration and storage behavior.
- Related documentation.

Use the current GitHub branch or source supplied by the user as the
basis for review.

## Development Workflow

### Phase 1 — Understand

Before designing changes:

1. Confirm the active milestone.
2. Identify what is already implemented.
3. Identify what remains incomplete.
4. Inspect relevant code and tests.
5. Identify compatibility and migration concerns.
6. Identify data-integrity and security risks.

Do not reimplement completed functionality.

### Phase 2 — Design

Before significant implementation:

1. Explain the problem.
2. Identify affected components.
3. Describe the proposed responsibility boundaries.
4. Identify alternatives where appropriate.
5. Explain important trade-offs.
6. Identify tests and documentation that will be needed.

If the proposal changes an accepted architectural decision, stop and
resolve that decision before proceeding.

Avoid unnecessary approval checkpoints for routine implementation
details when the architecture and requirements are already clear.

### Phase 3 — Implement

Prefer complete, coordinated implementation batches.

Provide:

- Complete contents of changed files.
- Complete contents of new files.
- Required migration code.
- Relevant tests.
- Documentation updates.
- Exact local verification commands.

Do not provide partial code when a complete file is required to
understand or apply the change.

Do not claim to have edited the user's local repository.

The user applies the changes locally and runs the verification.

### Phase 4 — Verify

The user runs the relevant tests and quality checks.

The normal verification commands are:

```bash
pytest -q
ruff check .
ruff format --check .
git diff --check
git status --short
```

Additional checks should be included when appropriate.

Review actual output.

If tests fail:

1. Identify the root cause.
2. Determine whether the failure is in the implementation, test,
   fixture, migration, or environment.
3. Correct the underlying issue.
4. Provide complete revised files.
5. Repeat verification.

Never dismiss a failure simply to advance the milestone.

### Phase 5 — Commit and Push

The user controls local Git operations.

After successful verification:

1. Summarize the changes.
2. Identify the files involved.
3. Recommend an appropriate commit message.
4. Wait for confirmation that changes are committed and pushed.

Do not claim changes are on GitHub until the user confirms or the
repository is independently verified.

### Phase 6 — Update Continuity

After the milestone is complete:

1. Update `docs/development/project-status.md`.
2. Update affected architecture documents.
3. Add or update an ADR when a significant decision warrants one.
4. Record test results.
5. Record unresolved risks.
6. Identify the next milestone.
7. Prepare the next conversation introduction.

## Context-Window Management

Do not wait until the conversation is unable to continue.

When a conversation becomes lengthy or approaches its context
capacity:

1. Stop starting unrelated work.
2. Finish or safely pause the current implementation batch.
3. Record completed work and outstanding tasks.
4. Record the exact files and functions involved.
5. Record unresolved questions and risks.
6. Confirm the latest test results.
7. Confirm whether changes were pushed.
8. Update the repository checkpoint when appropriate.
9. Prepare a continuation introduction.

If implementation is incomplete, explicitly identify what remains
unfinished.

Do not mark a milestone complete simply to create a clean handoff.

## Conversation Scope

Prefer one conversation per substantial milestone or tightly related
group of implementation tasks.

Examples:

- Project Import and Export completion.
- API stabilization.
- GUI framework evaluation and proof of concept.
- Construction execution architecture.

A conversation may contain multiple coordinated implementation
batches when they are closely related.

Avoid combining unrelated future milestones merely because the
conversation still has available context.

## Progress Reporting

Provide meaningful progress updates.

Distinguish clearly between:

- Designed.
- Approved.
- Implemented.
- Tested.
- Confirmed passing.
- Committed.
- Pushed.
- Documented.

Do not use arbitrary completion percentages.

Explain what remains and why it matters.

## Code and Architecture Expectations

WCE development must prioritize:

1. Correctness.
2. Data integrity.
3. Security.
4. Backward compatibility.
5. Maintainability.
6. Testability.
7. Documentation.
8. Performance and efficiency.

Use `ShockingMilk/project-foundation` as the shared development
standard.

Avoid:

- Hardcoded private machine paths.
- Unnecessary dependencies.
- Premature abstractions.
- Duplicate business logic.
- Silent data loss.
- Silent fallback behavior.
- Unverified claims.
- Unnecessary changes to working functionality.
- Treating proposed architecture as implemented functionality.

### Long-term integration direction

Unreal Engine integration is a required WCE milestone.

The core engine must remain independent of Unreal-specific
dependencies and implementation details. Integration should
occur through explicit adapters and stable data contracts.

The goal is to make WCE project data, blueprints, assets, and
construction outputs usable by an Unreal Engine construction
pipeline without making Unreal Engine a prerequisite for core
WCE functionality.

## End-of-Conversation Handoff

Before ending a substantial development conversation, provide:

### Completed

List what was actually completed.

### Verification

Record exact test and quality-check results.

### Git status

Record whether changes were committed and pushed, based on
confirmation.

### Remaining

List incomplete work, known defects, and unresolved design questions.

### Next action

Identify the exact next task and files to inspect.

### Next conversation introduction

Provide a ready-to-copy prompt for the next development conversation.

## Guiding Principle

A new conversation should be able to continue development by
consulting the repository rather than reconstructing the project's
history from memory.

**One continuous project. Multiple focused conversations. No loss
of engineering continuity.**
