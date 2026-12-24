# Which tests a change reaches

`lunit_find_affected(project, changed, transitive=True)`. Before an agent
repairs anything after a change to the code under test, it needs to know, in
one call, which test methods and mocks the change reaches.

## Input

- `project`: the `.lvproj`. The server must run in it.
- `changed`: `.vi` and `.lvclass` paths (a class or an interface). For a
  renamed or deleted VI, give the **old** path.
- `transitive`: also follow the project VIs below each test method
  (default). `False` looks only at what the test method's own diagram calls.

## What counts

- **Test classes:** every class in the project (libraries followed) that
  inherits from `Test Case.lvclass` or `Parameterized Test Case.lvclass`,
  through any number of project classes. A base class that an LUnit add-on
  installs in vi.lib counts when its name ends in `Test Case`. **Test methods:** their member VIs
  that LUnit runs ([test-methods.md](test-methods.md#the-methods-shape)).
- A test method is **affected** when a VI it calls (directly, or through
  project VIs below it with `transitive`) is:
  - a changed VI;
  - a member of a changed class;
  - a member of a class that inherits from a changed class or interface:
    its LMock mock, or a child class;
  - a subVI LabVIEW cannot find (renamed, moved or deleted). It is matched
    to a changed VI by file name, and listed as `(missing)` even when it is
    not in `changed`.
- A class's `Setup.vi` and `Teardown.vi` are checked in the same way. They run
  around every test method, so they are listed with their class but not
  counted as test methods.
- **Mocks to regenerate:** classes that inherit from a changed class and
  from LMock's `Mock.lvclass` (every LMock mock does). They come first in
  the answer: a mock that lags its interface breaks every test that uses it.
- **Classes that inherit it:** other child classes of a changed class, with
  the methods they now lack, so the agent checks their overrides.
- Inheritance follows **every** parent an `.lvclass` lists. An LMock mock
  lists `Mock.lvclass` first and the interface second.

## How it reads the project

Files only, except the diagrams: the `.lvproj`, `.lvlib` and `.lvclass` XML
give the classes, members and parents (`project.py`); `Read Diagram Nodes.vi`
(command `nodes`, [side-effects.md](side-effects.md)) gives each diagram's
subVI calls, in the project's application instance. Each VI is read once per
call. VIs in vi.lib, user.lib, instr.lib and LabVIEW's resource folder are
not followed. A VI that LabVIEW cannot read is listed as not read, and the
rest is still checked. A
call takes well under a second on LMock's Serial Driver example.

## Answer

```
changed: Serial.lvclass (class)
mocks to regenerate first (lmock_update_mock):
  <path>\Mock Serial\Mock Serial.lvclass (inherits Serial.lvclass)
classes that inherit it (check their overrides):
  Simulated Serial.lvclass (inherits Serial.lvclass)
affected test methods: 7 of 7 in 2 test classes
  <path>\Driver Test Case\Driver Test.lvclass
    Test 1 Correct Command is Sent on Read Voltage.vi: Mock Serial.lvclass:Create.vi (Serial.lvclass)
    ...
```

One line per affected method with the call path to the first changed VI it
reaches, VI names qualified by their class. A broken wire in an affected
method is listed under it (`Broken Wires.vi`).
