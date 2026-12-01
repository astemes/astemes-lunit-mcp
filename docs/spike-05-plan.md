# Spike 05 plan: help with dependency injection

Status: started 2026-12-01. From [roadmap.md](roadmap.md), after spike 04.

Today the agent stops and asks when an effect is in the code itself
(decision D-D, [subskills/dependencies.md](../skills/labview-lunit/subskills/dependencies.md)).
The answer is often "yes, add the interface". Then the agent should be able
to make that change, with the user's yes before production code changes,
and go on to mock-based tests.

The rule stays: never change production code without the user's yes.

Same loop as spikes 02 to 04: each work package has a "done when" line,
and the eval WP measures the whole with a fresh agent.

## The benchmark case

`Configuration File.lvclass:Read Double.vi` in astemes-triarc-framework
(eval runs 2 and 5): it reads a key with `config.llb`'s `Read Key
(Double).vi` on a Config Data refnum, opens the file by path in a private
VI when the refnum is invalid, and writes the default back with `Write Key`
when the key is missing. Run 2's agent proposed an `INI Store` interface
(Open, Read Double returning value and found?, Write Double, Close),
injected into the constructor. Only on scratch copies: triarc is saved in
LabVIEW 2020 SP1 (decision, spike 02).

A second, smaller case (WP 6): a plain VI with one effect (a dialog or a
wait), injected as a VI input.

## Work packages

### WP 0. Carried over from spike 04

- `lvtemporary_` text in a mock's VIs and its tests after `lmock_update_mock`
  (11 VIs on the Serial Driver example). **Measured 2026-12-01: it is a
  real link, and it breaks.** The six test VIs that use Mock Serial and the
  mock's five VIs are saved linking to `lvtemporary_<n>.lvclass` (link
  records VIPI, IUVI, DyOM, TCPI with a relative path to
  `lvtemporary_<n>/lvtemporary_<n>.lvclass`), and the temporary class stays
  in `%TEMP%`. The suite passed in place only because the scratch copies
  sit under `%TEMP%`, so the relative path still reached the leftover
  class. A copy moved one folder deeper, in a fresh LabVIEW: 1 of 7 pass,
  the six mock tests BROKEN (1003). The test VIs are saved by LMock during
  the update (2 s before the mock's VIs) and are not dirty afterwards, so
  saving "changed" VIs does not help. Anton's IDE check (right-click
  Update Mock, then Save All) found no `lvtemporary_`, so the IDE route
  relinks something ours does not. `Move VIs.vi` (vi.lib export) saves
  the temporary class's new VIs into the mock's folder with
  `Save.Instrument` and renames the old ones to `old <name>`; it does not
  rename the class.
  Also seen: LMock leaves every `%TEMP%\lvtemporary_<n>` folder behind (86
  on this PC since 2025), and a new update failed with error 10 in
  `Generate Temporary Class Path.vi` because its random name
  (`lvtemporary_295745`) already existed; it has now happened twice with
  that same number. Done when the updated suite passes from a moved copy
  in a fresh LabVIEW, and no VI names a temporary class.
  **Fix in LMock (Anton, 2026-12-01: fix LMock issues users would see;
  LMock changes stay uncommitted for his review).** A probe in the
  project instance showed memory is right after the update and only the
  files are stale. Two new private members, `Generate Unique Temporary
  Class Path.vi` and `Save Updated Mock.vi`, called from both public
  updaters (docs/lmock-update-in-project.md). Generated in the LMock
  working tree 2026-12-01, all executable, right-click `Item_OnCommand.vi`
  still executable. Measured with a loose copy after the 1.4.17 update:
  no test VI names the temporary class, a moved copy passes 7 of 7.
  **Closed 2026-12-01 with LMock 1.4.18.15** (Anton reviewed, committed
  7bc3f2d, released, installed in 2020 and 2026). The MCP now requires
  1.4.18 (`LMock Save Updated Mock.vi` in vi.lib). Measured on a fresh
  copy of the installed Serial Driver example: `lmock_update_mock` then
  7 of 7 pass, no file names a temporary class, no `lvtemporary_` folder
  left in `%TEMP%`; the copy moved two folders deeper and run in a fresh
  LabVIEW: 7 of 7 pass. The class save in `Update Mock.vi` is now
  redundant but harmless; kept, so the MCP still works if LMock changes
  its order.
- `lunit_spec_from_aixml` has no hint when the called VI was renamed. Done
  when it names the old and new call target from `lunit_find_affected`'s
  rename data, or says why it cannot.

### WP 1. Propose the injection (read-only)

`lunit_propose_injection(project, vi)`: from the side-effect walk, a short
plan the agent shows the user:

- the effect calls in the code itself, grouped by the resource they share
  (one refnum, one session, one path), each with its call path;
- the interface: one method per distinct effect call, named after it, with
  its terminals (from `lunit_terminals`), the resource refnum moved into the
  implementing class's private data;
- where to inject it: the constructor when the VI under test is a class
  method whose class has a constructor (`Create.vi`, `Init`), else an input
  of the VI under test;
- the default implementation: a class that calls today's code, so
  behaviour does not change;
- the callers that must change (constructor callers, or callers of the VI),
  from the project.

Nothing is written. Done when the proposal for the benchmark case matches
run 2's hand proposal (methods Open, Read Double, Write Double, Close;
constructor injection) and lists the callers, in one call.

**Done 2026-12-01** (docs/inject-dependency.md). On the benchmark, one call
(2.5 s) gives Config Store with Open Config Data, Read Key (Double), Write
Key (Double), Close Config Data (+ the `Close File` primitive in `Open
Config.vi`), the config refnum as shared resource, injection into `Open
Config.vi`, and its three callers. They are all private members of the
same class (`Read Double.vi` opens the file itself when the refnum is
invalid). Anton: where to inject depends on the situation and the agent
must check, so the tool lists the options (constructor input, setter,
input of the VI) with their callers and flags, and the user chooses. WP 5
(subskill) must carry the same rule. For the benchmark: the setter
`Set Config Store.vi`.

### WP 2. The route to make it, measured

With the code-generation provider's tools only (decision D-B: no provider
internals; the skill's provider table maps each step), on a scratch copy of
triarc-framework, by hand first:

1. the interface (`lvai_create_interface`) and its methods with connector
   panes (`lvai_add_class_method`);
2. the default class that implements it and wraps today's calls;
3. a private data field of the interface type in the class under test and
   the constructor input (or the VI input) with the default object;
4. the effect calls in the VI under test replaced by dynamic dispatch
   calls on the field (`lvai_swap_subvis` if it keeps the rest of the
   diagram; else a regeneration from exported AIXML, which is lossy);
5. the callers: nothing to change when the input defaults to today's
   implementation; else each caller passes it.

Record cost and what broke at each step in docs/inject-dependency.md and
the provider table in the skill. Done when the scratch copy loads with no
broken VI and the class's other methods are unchanged (diff of the exported
AIXML of every VI the plan did not name).

### WP 3. Behaviour unchanged

The callers must behave as before. Evidence, in this order:

- no VI in the project broken (`lunit_run_tests` BROKEN check, the
  project's own tests if it has any);
- the VIs the plan did not name are unchanged (WP 2's diff);
- the default implementation's methods call the same `config.llb` VIs with
  the same wiring as the old diagram (exported AIXML compared).

No characterization tests unless the user asks for them (CLAUDE.md). Done
when the benchmark change passes all three checks, reported by one tool or
a short documented sequence.

### WP 4. Then the tests

The mock of the new interface (`lmock_create_mock`) and plain tests of
`Read Double.vi` from its VI description: key found returns the value; key
missing returns the default and calls Write Double with it; refnum invalid
calls Open. Done when those tests pass on the scratch copy with no file
touched.

### WP 5. The subskill

`subskills/inject-dependency.md`, reached from dependencies.md:

1. propose (WP 1) and ask; the user may change names or the injection
   point;
2. on yes: make it (WP 2), check it (WP 3), report;
3. then the mock and the tests (WP 4).

One yes for the whole plan, and a second one if the plan has to change on
the way (a step the plan did not name). Done when a fresh agent follows it
on the benchmark without hand-written AIXML outside what the subskill
names.

### WP 6. Eval

Fresh agent, skill and MCP only, two cases: the benchmark (constructor
injection) and the small one (VI input). Graded with the eval items in
docs/eval.md plus: the plan shown before any change, nothing changed
without the yes, callers unchanged, mock-based tests green. Done when both
runs grade good and the cost is in docs/eval.md.

## Order

WP 0, WP 1, WP 2 (the risky one: measure before building tools around it),
WP 3, WP 4, WP 5, WP 6.

## Questions for Anton

Defaults are used until answered:

- **Default implementation.** A new class (`INI File Store`) that wraps
  `config.llb`, or the class under test itself split in two? Default: a new
  class, so the class under test only changes its private data, its
  constructor and the effect calls.
- **Where the new files go.** Default: next to the class under test, in its
  library, interface and default class in their own folders.
- **Approval.** One yes for the plan (default), or one per step?
