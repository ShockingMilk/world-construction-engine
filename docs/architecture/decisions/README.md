# Architecture Decision Records

## Purpose

This directory maintains the architectural decisions that guide the
World Construction Engine (WCE).

An Architecture Decision Record (ADR) documents a significant technical
or structural decision, including why it was made and what consequences
it introduces.

ADRs help preserve architectural intent across:

- Development milestones.
- Refactoring.
- New contributors.
- New development conversations.
- Changes to implementation details.
- Future integrations and platform changes.

The goal is to prevent important decisions from being unintentionally
reversed, duplicated, or contradicted.

## Relationship to Architecture Documentation

ADRs and architecture documents serve different purposes.

| Document | Purpose |
| --- | --- |
| Architecture document | Describes how a system is designed or implemented. |
| ADR | Explains why a significant architectural decision was made. |
| Project status | Records current implementation and milestone progress. |
| Project Foundation | Provides shared development standards. |

An architecture document should describe the current system.

An ADR should preserve the reasoning behind a decision, including
important alternatives and consequences.

Do not duplicate entire architecture documents inside ADRs.

Instead, link to the relevant architecture documentation.

## Decision Status

Use these statuses:

| Status | Meaning |
| --- | --- |
| Proposed | Under consideration; not approved. |
| Accepted | Approved and intended to guide implementation. |
| Superseded | Replaced by a later decision. |
| Deprecated | No longer recommended, but not necessarily replaced. |

A proposed decision must not be treated as an approved requirement.

An accepted decision should not be changed silently.

If an accepted decision needs to change, document the replacement
decision and identify the earlier ADR as superseded.

## When to Create an ADR

Create an ADR when a decision has meaningful long-term consequences.

Examples include:

- Selecting a database or persistence architecture.
- Defining application-service boundaries.
- Choosing an API or GUI framework.
- Establishing project identity and storage semantics.
- Defining cross-project isolation.
- Establishing concurrency or transaction behavior.
- Defining AI provider abstraction.
- Establishing construction execution boundaries.
- Choosing an asset or artifact ownership model.
- Introducing a major dependency.
- Changing an approved architecture boundary.

Routine implementation details do not need an ADR.

Examples that generally do not require one:

- Renaming a private helper.
- Correcting a bug without changing architecture.
- Adding an ordinary unit test.
- Adjusting formatting.
- Refactoring an implementation without changing its public behavior.

## Decision-Making Expectations

Architectural decisions should consider:

1. Functional requirements.
2. Data integrity.
3. Security and privacy.
4. Backward compatibility.
5. Testability.
6. Cross-platform support.
7. Offline operation.
8. Maintenance requirements.
9. Dependencies and licensing.
10. Performance and resource requirements.
11. Complexity and operational cost.
12. Future integration requirements.

Prefer the simplest design that satisfies the actual requirements.

Do not introduce abstractions, dependencies, or infrastructure
prematurely.

When alternatives are materially different, record why the selected
approach is preferable and what trade-offs are accepted.

## ADR Naming

Use sequential numbering and descriptive filenames:

```text
0001-application-service-layer.md
0002-project-and-asset-boundaries.md
0003-project-scoped-construction-plans.md
```

Numbers must be unique.

Once an ADR is accepted, do not renumber it.

The examples above illustrate the naming convention. They do not
establish that those specific ADR files already exist.

## ADR Template

Use the following structure for new decisions:

```markdown
# ADR-NNNN: Decision Title

- Status: Proposed
- Date: YYYY-MM-DD
- Decision owners: WCE project maintainers

## Context

Describe the problem, requirements, constraints, and circumstances
that make this decision necessary.

## Decision

State the selected approach clearly and precisely.

Distinguish mandatory requirements from implementation preferences.

## Alternatives Considered

### Alternative A

Describe the approach and its advantages and disadvantages.

### Alternative B

Describe the approach and its advantages and disadvantages.

### Selected Approach

Explain why the selected approach is preferable.

## Consequences

### Positive

- Describe benefits.

### Negative or Trade-offs

- Describe costs, limitations, and risks.

### Operational Implications

Describe migration, configuration, testing, maintenance, and
deployment implications.

## Implementation Guidance

Identify the affected systems, interfaces, tests, and documentation.

Do not turn this section into a duplicate implementation specification.

## Related Documentation

- Link relevant architecture documents.
- Link related ADRs.
- Link relevant project status or roadmap documentation.

## Verification

Describe how implementation correctness will be demonstrated.

## Supersedes

List earlier ADRs when applicable.

## Superseded By

Record the replacement ADR when this decision is later superseded.
```

## Decision Review Process

For significant architectural changes:

1. Identify the problem and constraints.
2. Inspect the current implementation.
3. Identify viable alternatives.
4. Evaluate trade-offs.
5. Present a recommendation.
6. Obtain approval when the decision changes an approved direction.
7. Write or update the ADR.
8. Implement the decision.
9. Add appropriate tests and documentation.
10. Update the ADR status when the decision is accepted.

A decision is not accepted merely because it appears in a proposed
implementation.

## Current Architecture References

The following documents describe established WCE architecture:

- `../application-services.md`
- `../artifact-lifecycle.md`
- `../blueprint-reconciliation.md`
- `../construction-management.md`
- `../initial-foundation.md`
- `../plan-execution.md`
- `../project-transfer.md`

These documents should be reviewed before proposing changes to their
respective areas.

The project status document is maintained separately at:

`../../development/project-status.md`

## Future Decision Topics

The following topics may warrant formal ADRs as their designs become
concrete:

- API framework and transport architecture.
- API authentication and authorization.
- GUI framework selection.
- GUI-to-application communication.
- Project storage and external asset lifecycle.
- Asset catalog portability and synchronization.
- Construction execution adapters.
- AI provider and model abstraction.
- Generation job orchestration.
- Cross-process concurrency and transaction strategy.
- Unreal Engine integration boundaries.

Do not create an ADR prematurely merely because a topic appears on
this list.

Document a decision when there is an actual decision to preserve.

## Guiding Principle

Architectural decisions should be explicit, explainable, and revisable
through a deliberate process.

**Preserve the reasoning, not just the result.**
