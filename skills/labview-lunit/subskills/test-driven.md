# Test-driven choice of tests

This is how every set of tests is chosen, unless the user asks for
something else.

Tests chosen against finished code overlap. Many of them fail for the same
cause, so a failure points nowhere, and one intended change breaks a stack
of tests at once while adding no information. Choosing tests the
test-driven way keeps only tests that each fail for a cause of their own.

## 1. Candidates

- List the test cases the specification asks for, each with the source of
  its expected value (rule 1). This is a list of candidates, not the final
  set: the loop drops many of them.
- **If the code under test already exists, act as if it did not.** Start
  from an empty implementation: outputs at their defaults and no error. Do
  not read the code to order or trim the list.
- Order the list from simple to general:
  1. the degenerate case (empty input, zero, the default);
  2. one ordinary value;
  3. the cases that force more code: a second value, a branch, a
     boundary, a loop, an error path.

## 2. The loop

1. **Pick** the simplest candidate that fails against the current
   implementation.
2. **Red:** it must fail against that implementation, on its assertion.
3. **Green:** extend the implementation by the least code that passes it
   and every test before it.
4. **Prune:** drop every remaining candidate that the implementation
   already passes. Note which test made it redundant.
5. **Repeat** until no candidates are left.

How the loop runs depends on whether the code exists.

### Existing code: the loop is the plan

Run the whole loop on paper, against an imagined implementation, before
writing any test.
- Red is one sentence per test: why it fails against the imagined code so
  far. If you cannot name a reason, drop the candidate.
- Green extends the imagined code. Nothing is run.
- The tests that survive are the plan. Write them in one batch (SKILL.md
  workflow step 5) and run them: every test must pass. A test that fails
  against a sourced expected value is a defect: keep the test and report
  it (rule 1).

### New code: one test at a time

Write each test when the loop picks it (SKILL.md workflow step 5).
- Red: run the class and see the new test fail on its assertion. A broken
  VI or an unexpected error is not a red test; fix the test.
- Green: write the least code that makes the test pass, then run the
  class. Every earlier test must still pass. If the user writes the code
  under test, hand the failing test over and wait for the code before the
  next test.

## The least code

The implementation, imagined or real, follows the rules of code written
test-first:
- While one value is tested, a constant is enough.
- Once two tests ask for different values, use the general code that the
  specification describes, not one branch per test input. A table of the
  test inputs and outputs is not an implementation.
- A branch, a limit or an error path enters only when a test needs it.

Example, a VI that converts volts to millivolts and clamps at 10 V:
1. `0 V gives 0 mV`: passes against the empty stub, whose output is 0 by
   default. Dropped.
2. `1.5 V gives 1500 mV`: fails. Least code: return the constant 1500.
3. `-3 V gives -3000 mV`: fails against the constant. Least code: multiply
   by 1000.
4. `2 V gives 2000 mV`: passes against "multiply by 1000". Dropped, made
   redundant by test 3.
5. `12 V gives 10000 mV`: fails, because nothing clamps yet. Least code:
   clamp.
6. `10 V gives 10000 mV`: passes against the clamp. Dropped.

Three tests remain, and each fails for a cause of its own.

## Parameterized classes and mocks

- **A case is a test.** It goes through the loop like a method, and a case
  that already passes is not added. A family of cases usually ends with
  the case that forces the general code and one case per boundary the
  specification names.
- **Mocks.** A call test and a reply test are separate tests in the loop
  ([mock-tests.md](mock-tests.md)). The first call test usually needs the
  call only; a second one is added when its inputs would fail against the
  code so far.

## Report

- The tests in the order the loop picked them, each with the reason it
  failed: stated for existing code, seen for new code.
- The candidates that were dropped, each with the test that made it
  redundant. The reviewer then sees that the omission was deliberate.
