# Dependency injection (spike 05)

When the side-effect check finds an effect in the code itself (not behind
an object the code receives), the code has to change before it can be
tested without touching the outside world. These tools help the agent
propose that change and, after the user's yes, make it
([spike-05-plan.md](spike-05-plan.md)).

## `lunit_propose_injection(project, vi)` (WP 1, read-only)

Writes nothing. Built on the side-effect walk (docs/side-effects.md).

1. **Effects in the code itself**, each with the library VI or primitive
   that causes it and the call path from the VI under test.
2. **Interfaces**, one per resource the effects share: the vi.lib folder
   of the callee (`config.llb`, `file.llb`, ...) or, for a primitive, the
   kind of effect. Suggested names: `config.llb` Config Store, file I/O
   File Store, network Connection, instrument I/O Instrument, command line
   Command Runner, registry or environment Environment, timing Clock, user
   dialog User Dialog; anything else `<kind> Port`. The user decides the
   names.
3. **Methods**: one per distinct callee in the group, named after it
   (`Read Key (Double).vi` becomes method `Read Key (Double)`), with its
   terminals when the callee is a VI (from `terminals`). The refnum the
   calls share (a Config Data refnum, a VISA session) moves into the
   implementing class's private data; the proposal names the refnum types
   it sees among the terminals.
4. **Where to inject: options, not a verdict.** Which one fits depends on
   the code (Anton, 2026-12-01: "a design decision which depends on the
   situation ... the agent should check"). The tool lists each option that
   applies, with the facts that decide it, and the agent reads the code
   and lets the user choose:
   - a constructor input, when the class (or an ancestor) has a
     constructor (a member named `Create`, `Init`, `Initialize`, `New`,
     `Construct` or starting with `Open`), with its callers; flagged when
     only the class itself calls it (objects are then made another way,
     and a test may have no place to pass the object in);
   - a setter `Set <interface>.vi` on the class, which the test calls
     before the VI under test; existing callers do not change;
   - an input of the VI under test, with its callers.
5. **The default implementation**: a class `<interface> (default)` whose
   methods call today's VIs, so behaviour does not change; the new input
   defaults to it, so callers need no change.
6. **Callers** of the constructor and of the VI under test. Found by a
   byte search of the project's VI files for the callee's name and its
   class name, confirmed with `nodes` (the callee path must match). With
   the default value they need no change.

Result text: sections in that order, then the line "Show this to the user
and ask before changing any code." A VI with no effects in the code
itself answers so and proposes nothing.

A primitive (no .llb) joins a library group when it has the same kind and
sits only in VIs that also make that group's calls (the `Close File`
inside `Open Config.vi` belongs to Config Store; a `Wait` there does not).


## Measured (2026-12-01)

Scratch copy of triarc-framework, `Configuration File.lvclass:Read
Double.vi`, 2.5 s with the server running (20 VIs read):

- One interface, Config Store (`config.llb`), five methods: Read Key
  (Double), Write Key (Double), Close Config Data, Open Config Data, and
  the `Close File` primitive in `Open Config.vi`, each with its call path
  and terminals.
- Shared resource: the config `Refnum`.
- Inject into `Configuration File.lvclass:Open Config.vi`; its three
  callers are all private members of the same class, so the setter note
  appears. That matches the code: `Read Double.vi` opens the file itself
  through `Open if Invalid Reference.vi`.

Offline tests: `server/tests/test_inject.py`.
