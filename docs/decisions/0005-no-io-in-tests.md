# ADR 0005: No I/O in tests; ask only when the code must change

Status: accepted

## Decision

A test never touches hardware, files, the network, the command line or
anything else outside the code under test.

- When the effect sits behind an object the code under test receives (an
  injectable class or interface), the agent mocks it with LMock and does
  not ask.
- When the effect is in the code itself, the code has to change before it
  can be tested. The agent stops and asks the user, with a proposal. It
  never changes production code without the user's yes.
- Where to inject a dependency (constructor input, setter, input of the VI
  under test) is decided per case after reading the code. The tools list
  the options with the facts that decide them; the user chooses.

## Context

Tests that touch the outside world are slow, flaky and need the hardware
or the files they touch. Human-written LUnit tests in real projects inject
an LMock mock of the interface. An agent that edits production code on its
own to make it testable would not pass review.

## Consequences

- `lunit_check_side_effects` runs before any test is written
  ([side-effects.md](../side-effects.md)).
- `lunit_propose_injection` proposes the change and writes nothing.
- Stopping to ask is the only reason the skill gives for asking the user
  during test writing; other questions go in the final report.
