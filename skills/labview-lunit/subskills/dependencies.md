# Side effects: mock or ask

Read this when `lunit_check_side_effects` reports an effect. The tool gives
the call path of each one.

- **Behind a seam.** The effect is reached through a dynamic dispatch call
  on an object the code receives (a constructor input or a VI input).
  - Make an LMock mock of that class or interface with
    `lmock_create_mock(project, interface)` and inject it.
  - Reuse a mock the project already has.
  - Do not ask the user.
  - Then read [mock-tests.md](mock-tests.md).
- **In the code itself.** Examples: a file opened by path, a VISA session
  opened inside the VI, a dialog. The code would have to change before it
  can be tested.
  - **Stop and ask the user.** Say what the effect is and where it is, and
    propose an interface for it.
  - Recommend where to inject it:
    - into the **constructor**, for long-lived collaborators (drivers,
      loggers, file stores);
    - as an **input of the VI under test**, for a single call or a pure
      function with one effect.
  - The user decides. Do not change production code yourself.
- **No effects.** Pure code needs nothing.
