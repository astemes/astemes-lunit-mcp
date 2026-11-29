# Side-effect check

Spike 02, WP 5. `lunit_check_side_effects(vi)` tells the agent, before it
writes a test, whether the VI under test reaches the outside world, and
whether that happens behind an object it receives (mock it) or in the code
itself (stop and ask, decision D-D).

## `Read Diagram Nodes.vi`

Input `VI Path`. Output `Report`: one line per object on the block diagram,
structures included (LabVIEW's `TRef Traverse for References.vi`, class
`Node`; `{LV.Diagram} All Objects[]` lists only the top level, measured
2026-11-29 on a For Loop and an Event Structure), as
`<class name>\t<label text>\t<callee path>`. The label of a primitive is its
palette name (`Scan From String`) unless it was relabelled. The callee path
is set for subVI nodes (`SubVI`, `DynamicDispatchSubVI`, ...). Nothing is
changed or saved.

The VI reference is closed only after the loop. Closing it while the loop
still runs invalidates every object reference (error 1055 on all but the
first objects), measured 2026-11-29.

Server command: `nodes`, a1 = VI path.

## The walk (Python, `effects.py`)

Breadth first from the VI under test, at most `limit` VIs (400):

- Project VIs are read with `nodes`. Library VIs (under `vi.lib`,
  `resource`, `instr.lib`, `user.lib`) are not opened; they and the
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
- A project VI is never judged by its name (a class may have a `Delete.vi`).
- A `DynamicDispatchSubVI` call into a class that is not the VI's own class
  or one of its ancestors is a **seam**. The walk still follows the call into
  the class's own implementation; effects found there are listed "behind a
  seam", because a mock replaces them.

Result: the effects in the code itself (with the call path), the seams
(class and methods), and the effects behind seams.

The classification table lives in Python for now. It is data, not logic;
moving it to a LabVIEW lookup VI is a later step if CI needs the check.

## Measured (2026-11-29, scratch copies)

| VI | Result |
| --- | --- |
| LMock Serial Driver `Driver.lvclass:Read Voltage.vi` | clean; seam `Serial.lvclass`: `Read.vi`, `Write.vi` |
| `Driver.lvclass:Create.vi`, `Simulated Serial:Read.vi` | clean |
| `Serial Logging Decorator:Write.vi` | clean; seams `Log.lvclass`, `Serial.lvclass` |
| triarc-framework `Configuration File:Read Double.vi` | file I/O: `Read Key (Double).vi`, `Not A Config Data Refnum.vi` |
| triarc-framework `Configuration File:Open Config.vi` | file I/O: `Open Config Data.vi` |
| triarc-framework `Configuration File:Commit Write.vi` | file I/O in `Close Config.vi` (own class); seam `Base.lvclass` |

## Limits

- Calls by reference (Call By Reference, Start Asynchronous Call) are not
  followed; the walk sees only the node.
- A relabelled primitive is judged by its new label.
- Property and invoke nodes are not judged.
