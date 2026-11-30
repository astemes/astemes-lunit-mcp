# Which tests a change reaches

Spike 04, WP 1. `lunit_find_affected(project, changed, transitive=True)`.
Real projects spend more time on tests that broke than on new ones. Before
an agent repairs anything it needs to know, in one call, which test methods
and mocks a change to the code under test reaches.

## Input

- `project`: the `.lvproj`. The server must run in it (as for every tool).
- `changed`: `.vi` and `.lvclass` paths (a class or an interface). For a
  renamed or deleted VI, give the **old** path.
- `transitive`: also follow the project VIs below each test method
  (default). `False` looks only at what the test method's own diagram
  calls.

## What counts

- **Test classes:** every class in the project (libraries followed) that
  inherits from `Test Case.lvclass` or `Parameterized Test Case.lvclass`,
  through any number of project classes. **Test methods:** their member VIs
  whose name starts with `test` (LUnit's rule).
- A test method is **affected** when a VI it calls (directly, or through
  project VIs below it with `transitive`) is:
  - a changed VI;
  - a member of a changed class;
  - a member of a class that inherits from a changed class or interface:
    its LMock mock, or a child class;
  - a subVI LabVIEW cannot find (renamed, moved or deleted). It is matched
    to a changed VI by file name, and listed as `(missing)` even when it is
    not in `changed`.
- **Mocks to regenerate:** classes that inherit from a changed class and
  from LMock's `Mock.lvclass` (every LMock mock does). They come first in
  the answer: a mock that lags its interface breaks every test that uses it.
- **Classes that inherit it:** other child classes of a changed class, so
  the agent checks their overrides.
- Inheritance follows **every** parent an `.lvclass` lists. An LMock mock
  lists `Mock.lvclass` first and the interface second, so following only
  the first (as the side-effect check does for seams) misses the mock.

## How it reads the project

Files only, except the diagrams: the `.lvproj`, `.lvlib` and `.lvclass` XML
give the classes, members and parents (`project.py`); `Read Diagram Nodes.vi`
(command `nodes`, docs/side-effects.md) gives each diagram's subVI calls, in
the project's application instance. Each VI is read once per call. VIs in
vi.lib, user.lib, instr.lib and resource are not followed.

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

One line per affected method with the call path to the first changed VI
it reaches, VI names qualified by their class. A broken wire in an affected
method is listed under it (`Broken Wires.vi`).

## Measured (2026-11-30, a copy of LMock's Serial Driver example)

- `Serial.lvclass` (interface): `Mock Serial` as the mock to regenerate,
  `Simulated Serial` and `Serial Logging Decorator` as children, all 7 test
  methods affected. 0.5 s.
- `Driver.lvclass:Read Voltage.vi`: the 3 `Driver Test` methods, not the 4
  decorator tests. 0.1 s direct, 0.4 s transitive.
- `Log.lvclass`: `Mock Log`, `String Indicator Logger`, and 2 of the 4
  decorator tests (the two that check the log).
- `Read Voltage.vi` renamed on disk to `Read Volts.vi` before the project
  was opened: `Read Diagram Nodes.vi` reports the node with its label
  `Read Voltage.vi` and an empty path, and no broken wire. The 3 tests are
  listed as `Read Voltage.vi (missing)`.
