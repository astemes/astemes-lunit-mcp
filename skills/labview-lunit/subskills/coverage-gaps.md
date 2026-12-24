# Propose what to test next

Read this when the user asks what is not tested, what to test next, or how
well the tests cover the code. The result is a ranked proposal. Write tests
only after the user picks from it.

## 1. What runs

`lunit_find_gaps(project)`, or with `target` for one class, library or VI.
It lists every public VI in one of three groups: no test reaches it, it only
runs below other code, or a test calls it. It shows which VIs run, not what
the tests check, so a VI in the third group can still have gaps.

## 2. What is checked

Take each behaviour from the specification: the user's requirement, a
manual, a VI description. For the VIs that a test calls, compare the
behaviours with the test names, and with the cases of a parameterized class
(`lunit_get_test_cases`). A gap is:

- an error path the specification names, with no test for it. "Makes an
  error of its own" in the list points at one;
- a value, a limit or a mode the specification names, with no case;
- a behaviour that no test name mentions.

Open a test only when its name does not say what it checks. If the code has
no specification, say so: propose the VI, and ask for the expected behaviour
instead of reading it from the code.

## 3. Rank

Put first the gap where a defect would do most harm and be noticed least:

1. A documented behaviour with logic of its own (a calculation, parsing, a
   decision) that no test reaches. More callers rank higher.
2. A documented error path or limit without a test, in a VI that is tested
   otherwise.
3. Logic that only runs below other code, when a failure there would not
   point to it.
4. Further documented values without a case.

Leave out, and say so in one line:

- VIs that only read or write class data, or have no nodes (SKILL.md,
  rule 3);
- a demo, a user interface or another top-level VI;
- a simulator or a test double;
- a candidate that an existing test already covers
  ([test-driven.md](test-driven.md)).

A VI with side effects in its own code keeps its rank, with a note that its
test needs a change to the code first ([dependencies.md](dependencies.md)).

## 4. Report

At most five proposals, in order. For each: the VI and the behaviour, why it
comes at that place, the source of the expected value (or the question, if
there is none), and what the test needs (a mock, a case in an existing
class, a change to the code). End by asking which ones to write.
