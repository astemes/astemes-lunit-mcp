# Side effects and dependency injection

Before an agent writes a test, it must know whether the VI under test
reaches the outside world, and whether that happens behind an object it
receives (mock it) or in the code itself (stop and ask, with a proposal)
([ADR 0005](decisions/0005-no-io-in-tests.md)).

## `Read Diagram Nodes.vi` (command `nodes`)

Input `VI Path`. Output `Report`: one line per object on the block diagram,
structures included, as `<class name>\t<label text>\t<callee path>`.

- Objects are found with LabVIEW's `TRef Traverse for References.vi` (class
  `Node`); `{LV.Diagram} All Objects[]` lists only the top level.
- The label of a primitive is its palette name (`Scan From String`) unless it
  was relabelled. The callee path is set for subVI nodes (`SubVI`,
  `DynamicDispatchSubVI`, ...); a subVI LabVIEW cannot find has its label and
  an empty path.
- The VI reference is closed only after the loop; closing it earlier
  invalidates every object reference (error 1055).
- Nothing is changed or saved.

`lunit_find_affected` uses the same command ([impact.md](impact.md)).

## `lunit_check_side_effects(vi, limit)`

The walk is in Python (`effects.py`), breadth first from the VI under test,
at most `limit` VIs (400):

- Project VIs are read with `nodes`. Library VIs (under `vi.lib`,
  `instr.lib`, `user.lib`, or LabVIEW's own `resource`) are not opened; they and the
  primitives are judged by name and path:
  - file I/O: file and config-file primitives and `file.llb`, `config.llb`
  - network: TCP, UDP, HTTP, WebSocket
  - instrument I/O: VISA, GPIB, Serial, DAQmx, IMAQ, FPGA, `instr.lib`
  - command line: System Exec
  - registry or environment
  - timing: waits, the clock
  - user dialogs
  - by node class: globals, shared variables, Call Library Function, CIN,
    Python node, .NET and ActiveX
- Library VIs that only look at a value (refnum checks such as `Not A Config
  Data Refnum.vi`) are not effects.
- A project VI is never judged by its name (a class may have a `Delete.vi`).
- A `DynamicDispatchSubVI` call into a class that is not the VI's own class
  or one of its ancestors is a **seam**. The walk still follows the call
  into the class's own implementation; effects found there are listed
  "behind a seam", because a mock replaces them. What the code reaches
  itself is walked first, so a VI reached both ways counts as the code's own.
- A VI below the VI under test that LabVIEW cannot read (a password, a
  missing or broken file) does not stop the walk. It is listed as not read,
  because its effects are unknown.
- A dynamic dispatch call into the VI's own class or an ancestor is listed
  apart. LMock cannot replace it; a child class that overrides the method, a
  test double, can. That fits a class that is made to be inherited.

Result: the effects in the code itself (with the call path), the seams
(class and methods), and the effects behind seams. When there are effects
in the code itself, the result says that a mock of the seams does not
remove them.

The classification table is data in Python, not a LabVIEW lookup VI.

Examples:

| VI | Result |
| --- | --- |
| LMock Serial Driver `Driver.lvclass:Read Voltage.vi` | clean; seam `Serial.lvclass`: `Read.vi`, `Write.vi` |
| `Serial Logging Decorator:Write.vi` | clean; seams `Log.lvclass`, `Serial.lvclass` |
| triarc-framework `Configuration File:Read Double.vi` | file I/O: `Read Key (Double).vi` and others in `config.llb` |
| triarc-framework `Configuration File:Commit Write.vi` | file I/O in `Close Config.vi` (own class); seam `Base.lvclass` |

### Limits

- Calls by reference (Call By Reference, Start Asynchronous Call) are not
  followed; the walk sees only the node.
- A relabelled primitive is judged by its new label.
- Property and invoke nodes are not judged.

## Propose an injection

`lunit_propose_injection(project, vi, limit)` writes nothing. It is built on
the same walk, for a VI with effects in the code itself, and answers in this
order:

1. **Effects in the code itself**, each with the library VI or primitive
   that causes it and the call path from the VI under test.
2. **Interfaces**, one per resource the effects share: the vi.lib folder of
   the callee (`config.llb`, `file.llb`, ...) or, for a primitive, the kind
   of effect. Suggested names: `config.llb` Config Store, file I/O File
   Store, network Connection, instrument I/O Instrument, command line
   Command Runner, registry or environment Environment, timing Clock, user
   dialog User Dialog; anything else `<kind> Port`. The user decides the
   names. A primitive joins a library group when it has the same kind and
   sits only in VIs that also make that group's calls (the `Close File`
   inside an `Open Config.vi` belongs to Config Store; a `Wait` there does
   not).
3. **Methods**: one per distinct callee in the group, named after it
   (`Read Key (Double).vi` becomes `Read Key (Double)`), with its terminals
   when the callee is a VI. The proposal names the refnum types the calls
   share (a Config Data refnum, a VISA session). The refnum stays where it is
   and goes through the methods, or a class that implements the interface
   holds it; the second way changes every VI that uses the refnum.
4. **Where to inject: options, not a verdict.** Each option that applies,
   with the facts that decide it; the agent reads the code and the user
   chooses:
   - a constructor input, when the class (or an ancestor) has a constructor
     (a member named `Create`, `Init`, `Initialize`, `New`, `Construct` or
     starting with `Open`), with its callers; flagged when only the class
     itself calls it (objects are then made another way, and a test may
     have no place to pass the object in);
   - a setter `Set <interface>.vi` on the class, which the test calls before
     the VI under test; existing callers do not change;
   - an input of the VI under test, with its callers. A dynamic dispatch VI
     has other versions, in the classes above and below, that share its
     connector pane; they are listed, because each needs the same input.

   When the VI belongs to an interface (`NI.LVClass.IsInterface`), there is no
   private data for a constructor or setter to store the object in. The
   proposal says so and lists the project's classes that implement the
   interface.
5. **The default behaviour**: the interface's own methods call today's VIs.
   LabVIEW runs them when a VI input of the interface type is unwired and
   when a private data field of that type is at its default, so behaviour
   does not change and callers need no change. A separate default class is
   needed only when the implementation has to hold data itself.
6. **Callers** of the constructor and of the VI under test, found by a byte
   search of the project's VI files for the callee's name and its class
   name, confirmed with `nodes`.

It ends with "Show this to the user and ask before changing any code." A VI
with no effects in the code itself answers so and proposes nothing. On
triarc-framework's `Configuration File.lvclass:Read Double.vi` it answers in
about 2.5 s with one interface, Config Store, and the config refnum as the
shared resource.

## Make the injection

There is no tool of ours for the change: it is made with the provider's
tools, after the user's yes, and the skill holds the steps
(`skills/labview-lunit/subskills/inject-dependency.md`). What the steps rest
on, with labview-mcp 4.0.2 in LabVIEW 2026:

- A VI is regenerated from its exported AIXML at the same path. The connector
  pane, the icon, the class membership and a dynamic dispatch pane survive;
  the diagram gets a new layout.
- A VI input goes on a free slot, optional. A class that gets a setter gets a
  private data field of the interface type and a static method that bundles
  it (`Set <interface>.vi`); the VI reads the field with `Unbundle By Name`.
- A primitive such as `Two Button Dialog` has no error terminals and runs
  whatever error comes in. The call that replaces it gets no error in, and
  its error is merged into the VI's error out.

A run costs about 15 s of tool time per interface with one method.

On fixture F ([fixtures/README.md](../fixtures/README.md#fixture-f-log-cleaner-a-dependency-to-inject))
the route gives a File Store with three methods and a Clock with one, each
with a setter:

- `Create.vi` keeps its file, and the exported `Delete Old Files.vi` differs
  only in the four calls, the two objects and the error merge.
- With nothing injected it does the same as before on real files, a locked
  file and a missing folder included.
- With mocks, ten plain methods and one parameterized method with three cases
  cover the specification and touch no file. A mock's `When` replies are a queue, so three files need three
  replies of `File Directory Info.vi`, in order.

Known limit: for code that sits in an interface the skill stops at the
proposal. There is no private data to hold the object, so where it goes is a
design decision about the implementing classes, and the user makes it.

Offline tests: `server/tests/test_inject.py`.
