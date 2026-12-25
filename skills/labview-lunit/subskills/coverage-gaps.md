# Propose what to test next

Read this when the user asks what is not tested, what to test next, or how
well the tests cover the code. The result is a ranked proposal. Write tests
only after the user picks from it.

## 1. What runs

`lunit_find_gaps(project)`, or with `target` for one class, library or VI.
It lists every public VI in one of three groups: no test reaches it, it only
runs below other code, or a test calls it. It shows which VIs run, not what
the tests check, so a VI in the third group can still have gaps.

A VI that no test reaches is not a gap by itself. Code written test-first
has a test for each behaviour somebody asked for, and what is left over is
often glue, a user interface or a demo.

## 2. Main behaviours

Take each behaviour from the specification: the user's requirement, a
manual, a VI description, a comment that states a rule. Compare them with
the test names, and with the cases of a parameterized class
(`lunit_get_test_cases`). Open a test only when its name does not say what
it checks. A behaviour with no test is a gap.

If every main behaviour has its test, say so and propose no more of them.
Go on to step 3, where a suite like that usually has its gaps.

## 3. Edge cases, bad input and error paths

Go through the public VIs that take input or change state, also those with
many tests. For each, ask which of these can happen and has no test:

- nothing: an empty string, an empty array, zero items;
- a name, key or index that does not exist, or one that exists already;
- a value at and just past a limit, `NaN`;
- a call too early, twice, once too often, or after the object is closed;
- a dependency that returns an error, or a call with an error on `error in`:
  is the state unchanged, and does nothing get reported as done?

Then read the diagram to see what the code does with the input. Keep the
candidate if the code makes no decision about it (a status output left
unwired, state written although an error came in), or if it makes one that
no test checks. Drop it if the input cannot get there.

Ask of each candidate whether the caller could have prevented it by passing
valid data. What a user, a device or a file supplies, what depends on the
state at run time, and an error from a dependency can not be prevented that
way. A wrong constant or the wrong method can: rank it last, and where it is
possible propose a change that makes the invalid value impossible to pass (an
enum or a class in place of a string, a required input) instead of a test.

The diagram tells which input is worth a test. It never gives the expected
value: that comes from the specification, or else it is a question to the
user ("What shall a second Open do: an error, or nothing?").

## 4. Rank

Put first the gap where a defect would do most harm and be noticed least:

1. A main behaviour with logic of its own (a calculation, parsing, a
   decision) that no test checks, directly or below other code.
2. An edge case or error path that valid callers can run into and that
   leaves wrong state, a wrong value or a false report behind.
3. An error path or limit that the specification names and the code handles,
   without a test.
4. Input that a caller prevents by passing valid data.

Leave out, and say so in one line:

- VIs that only read or write class data, or have no nodes (SKILL.md,
  rule 3);
- a demo, a user interface or another top-level VI, and code that only
  connects tested parts;
- a simulator or a test double;
- a candidate that an existing test already covers
  ([test-driven.md](test-driven.md)).

A VI with side effects in its own code keeps its rank, with a note that its
test needs a change to the code first ([dependencies.md](dependencies.md)).

## 5. Report

Start with one line on whether the main behaviours are covered. Then at most
five proposals, in order; fewer is a good answer, and so is "stop here". For
each: the VI and the behaviour, why it comes at that place, the source of
the expected value (or the question, if there is none), and what the test
needs (a mock, a case in an existing class, a change to the code). End by
asking which ones to write.
