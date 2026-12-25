# What the tests leave out

`lunit_find_gaps(project, target="")` lists the public VIs of a project's
code by what the tests do with them. It reads files and block diagrams the
way `lunit_find_affected` does ([impact.md](impact.md#how-it-reads-the-project))
and runs nothing. How an agent turns the list into a ranked proposal is in
the skill (`subskills/coverage-gaps.md`).

## What counts as code under test

Every public VI under My Computer: members of classes and libraries, and VIs
listed on their own. Left out, and named or counted in the answer:

- test classes, LMock mocks, and everything in the project folder that holds
  most of the test classes (hand-written test doubles, helpers);
- interfaces: their methods have no code to test;
- VIs that are private, protected or community, or sit in such a folder or
  class. They are tested through the public VIs.

`target` (a `.lvclass`, `.lvlib` or `.vi`) limits the list. The walk still
starts from every test in the project.

## The three groups

- **A test calls it:** from the test method's own diagram, or from a helper
  VI of the test class.
- **Only runs below other code:** a test reaches it through another project
  VI, shown as the call path.
- **No test reaches it.** A VI that only a `Setup.vi` or `Teardown.vi` reaches
  is here too, with that VI named: they run around tests and check nothing.

## Dynamic dispatch

A diagram names the method of the wire's class, not the version that runs.

- When a test uses a mock, a call from the code into the class or interface
  it stands in for runs the mock. The real method is not counted.
- A call into a parent's method counts for a child's version when the same
  test also uses the child class. The answer says `(through <parent>)`. A
  test that uses two children of one parent counts for both.

## Facts for ranking

After each VI: how many project VIs call it (tests not counted; a call
into a parent's method counts for each version); that it calls
`Error Cluster From Error Code.vi`; that it only reads or writes class data,
or has no nodes; and the kinds of side effects in the code
([side-effects.md](side-effects.md)).

## Limits

- It shows that a VI runs in a test, not that the test checks its result.
  Missing edge cases and error paths do not show in the list.
- A VI called by path or by a static VI reference is not followed.
- Code that a framework in vi.lib calls back is not followed. In a class with
  a message handler (a `Handle Messages.vi` that overrides the framework's), a
  VI that only the handler calls is listed as reached by no test, also when a
  test sends the message.
