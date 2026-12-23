# Inject a dependency

Read this when `lunit_check_side_effects` finds an effect in the code
itself. It changes production code, so nothing here starts before the
user's yes.

## 1. Propose and ask

1. Run `lunit_propose_injection(project, vi)`. It writes nothing.
2. Read the code: how objects of the class are made, who opens and closes
   the resource, who calls the VI. The proposal lists the places where the
   object can go in, with the facts for and against each. No place is right
   for every class.
3. Show the user one plan and ask for a yes:
   - the interface, its methods and what each one wraps;
   - where the object goes in, and why there;
   - **every file that is made or changed.** For a dynamic dispatch VI that
     gets a new input, that is every version of it in the project;
   - that callers and behaviour stay as they are.
4. The user may choose other names or another place. When the plan has to
   change on the way (one more VI, another terminal), stop and ask again.

Give the plan to the user instead of making the change when it regenerates
VIs you cannot read back completely (step 2.4), or when the user would
rather do it by hand.

**Code in an interface:** stop after the proposal. An interface has no
private data to hold the object, so where it goes is a design decision about
the classes that implement the interface. Show the user the proposal and
those classes, and leave the design to them.

## 2. Make the change

The provider's tools are in
[../references/codegen-providers.md](../references/codegen-providers.md).
Stop the lunit server (`lunit_stop_server`) and work with the project closed
unless a tool needs it open. The project should be under version control
with no open changes; if it is not, tell the user before you start.

1. **The interface**, next to the code under test, in a folder of its own.
2. **Its methods.** Each one makes the call that the code makes today, with
   the same inputs. This is the default behaviour: an input left unwired, or
   a private data field nobody set, runs the interface's own methods.
   - No separate default class is needed.
   - Name and type the terminals after what the code under test uses, not
     after everything the library VI offers. An input the code leaves
     unwired today stays inside the method, unwired.
   - A reference the methods share (a file or VISA reference) goes in and
     out of the methods as it does today.
3. **The place where the object goes in:**
   - an input of the VI: optional, on a free slot of the connector pane. No
     other slot moves;
   - a setter or a constructor input: a private data field of the interface
     type, and for a setter a method `Set <interface>.vi`. Only a class has private data, an
     interface has none.
4. **The call.** Export the VI to AIXML and keep that file. Replace the
   effect's node by a `Call` to the interface method and generate the VI at
   the same path.
   - Get the object from the input, or with `Unbundle By Name` from the
     class wire.
   - If today's node has no error terminals, leave the new call's error
     input unwired and merge its error into the VI's error out. Otherwise
     an error that comes in would now skip the call.
   - Before you generate, check that the export holds every node of the
     diagram. If one is missing, leave the VI to the user.

## 3. Check it before any test

- **Read the answer of every step before the next one.** When a generate
  step is refused, the old VI is still on disk.
- **Never run the changed VI to see whether it works.** Until the mock is in
  place it does the real thing: a dialog stops LabVIEW until someone
  answers it.
- `lunit_check_side_effects(vi)` says "No side effects in the code itself"
  and lists the new interface as a seam.
- Export the changed VI and compare it with the export from before. Only
  the effect's node, the object and the error merge differ.
- The changed VIs, the callers and the other versions of a dynamic dispatch
  VI are executable.
- Version control shows no changed file that the plan did not name.

If a check fails, restore the files that the plan names from version
control, after asking the user.

## 4. Test and report

Make the mock with `lmock_create_mock`, then go on with
[mock-tests.md](mock-tests.md). Tests cover the VI, not the interface's own
methods: those are the thin wrap around the outside world.

Tell the user:

- what was made and changed, and that callers did not change;
- that the diagram of a regenerated VI has a new layout;
- where the new interface is, when it still has to be placed in the project
  tree;
- what no test covers: the interface's own methods.
