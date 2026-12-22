# Side effects: mock or ask

Read this when `lunit_check_side_effects` reports an effect. The tool gives
the call path of each one.

- **Behind a seam.** The effect is reached through a dynamic dispatch call
  on an object the code receives (a constructor input or a VI input).
  - If it is an interface, make an LMock mock with
    `lmock_create_mock(project, interface)` and inject it.
  - If it is a class, mock an interface that it implements when the code
    receives that interface. Otherwise the code has to change: ask, as
    below.
  - Reuse a mock the project already has.
  - Do not ask the user.
  - Then read [mock-tests.md](mock-tests.md).
- **In the code itself.** Examples: a file opened by path, a VISA session
  opened inside the VI, a dialog. The code would have to change before it
  can be tested.
  - **Stop and ask the user.** Say what the effect is and where it is, and
    propose an interface for it.
  - `lunit_propose_injection(project, vi)` writes that proposal and lists the
    places where the object could go in: a constructor input, a setter, an
    input of the VI. No place is right for every class. Read how the code
    makes its objects and who calls it, and say what speaks for each.
  - The user decides. Change production code only after a yes to a plan that
    names every file: [inject-dependency.md](inject-dependency.md).
- **Dynamic dispatch methods of the class itself.** The class is made to be
  inherited. Test it through a test double: a small child class in the Test
  Doubles folder that overrides those methods with fixed answers. The code
  under test does not change.
- **Not read.** LabVIEW could not open a VI below the one under test (a
  password, a missing or broken file), so its effects are unknown. Ask the
  user what it does; do not take it for pure code.
- **No effects.** Pure code needs nothing.
