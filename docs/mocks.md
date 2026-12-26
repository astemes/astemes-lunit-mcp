# Mocks (LMock)

Tests do not touch hardware, files, the network or the command line
([ADR 0005](decisions/0005-no-io-in-tests.md)). The code under test gets its
I/O through a class or interface, and the test passes in an LMock mock of it.
See lmock.astemes.com and the LMock repository. The MCP needs LMock 1.4.18 or
later.

## How a test uses a mock

As in LMock's Serial Driver example (`Driver Test.lvclass`):

1. `Mock <X>.lvclass:Create.vi`.
2. Expected calls: `LMock.lvlib:One.vi` (or another count) with a comparator
   instance (`One Identical Inputs.vi`), then the mock's method with the
   expected inputs. Canned outputs: the mock's `When <method>.vi`.
3. Create the code under test with the mock, call it, destroy it.
4. `LMock Verifier.lvclass:Verify.vi` (LUnit Test Case In, Mock,
   Description) records the result in the test.

The method spec builder writes this chain ([method-spec.md](method-spec.md)).

## `lmock_create_mock(project, interface, mock_name, folder, project_folder)`

Generates the mock with LMock's own generator, what the right-click
**Mock...** menu does, without the dialog.

- `interface`: the `.lvclass` of the interface to mock. A class that is not
  an interface is refused: the mock inherits LMock's `Mock.lvclass`, and
  LabVIEW allows one parent class (the generator answers error 1704). Mock an
  interface that the class implements, or write a child class as a test
  double.
- `mock_name`: default `Mock <interface name>`.
- `folder`: the disk folder the mock's folder goes into; default the folder
  that holds the project's mocks, else its test classes, else the project's
  folder. A missing folder is created below the project, elsewhere only when its parent
  exists.
- `project_folder`: default the virtual folder that holds most `Mock ...`
  classes, else `<test folder>/Test Doubles`.

**Checks before anything is written:** the interface is a `.lvclass` file
that is an interface (`NI.LVClass.IsInterface`);
the name is a valid file name; the mock's folder does **not** exist; the
server is not running in another project. LMock's generator VIs have
automatic error handling, so an error inside them (for example error 7 for a
missing destination folder) shows a dialog that blocks the server until a
person closes it. The checks keep every known cause ahead of the call.

**Result:** the mock class path, the project folder and the created files
(the class, `Create`, one VI and one `When` VI per dynamic dispatch method).
On an error an empty mock folder is removed again.

### `Create Mock.vi`

Inputs: `Interface Path`, `Mock Class Path`, `Project Path`, `Project
Folder`, `error in`. Outputs: `Report` (created files, one per line), `error
out`.

1. `Create Folder` for the mock's folder.
2. `LMock Mock Class Generator.lvclass:LMock Generate Mock Class.vi`
   (Source Class Path, Destination Class Path, Add to lvproj? = false).
3. `Project:Open`, `Find Project Folder.vi`, `AddItem` (Type `LVClass`),
   `{LV.Project} Save`.

The generator's own `Add to lvproj?` adds to the *active* project, which in
the server's application instance is not reliable, so `Create Mock.vi` adds
it.

## `lmock_update_mock(project, mock)`

Updates a mock after its interface changed (a method added or removed):
LMock's right-click **Update Mock**, without the active project and without a
dialog.

- **Checks before anything is written:** `mock` is a `.lvclass` in the
  project and inherits LMock's `Mock.lvclass`; the installed LMock is
  1.4.18 or later. The check is by file, because the update saves the mock in
  one of two ways: LMock 1.4.18 to 1.5.0 has `LMock Save Updated Mock.vi`,
  LMock 1.5.1 and later has `LMock Add Missing Methods.vi`.
- `update_mock` → `Update Mock.vi` opens the project, calls `LMock Mock Class
  Updater.lvclass:LMock Update Mock Class In Project.vi` from vi.lib
  ([lmock-update-in-project.md](lmock-update-in-project.md)), saves the mock
  class and saves the project. The mock keeps its project folder.
- It calls the installed LMock, never the LMock source: the source generator
  would make the mock inherit the source copy of `Mock.lvclass`.
- Returns the mock's member VIs and the files added to and removed from the
  mock's folder. Tests that use a removed method stay broken; the agent
  fixes them after.
- After an interface change the classes that implement it must override the
  new method too. Until they do, every test breaks; that is the code's
  change, not the mock's. `lunit_find_affected` names them.

A regenerated mock of the Serial Driver example takes about 13 s; the
example's 7 tests pass after it, also from a copy moved to another folder
in a fresh LabVIEW.

## Known limits

With LMock 1.5.0 and earlier, `lmock_update_mock` fails with error 1508 from
LMock's `Overrid Dynamic Dispatch VIs.vi`, and writes nothing, when a method
new to the interface is inherited along two parent interfaces.

With LMock 1.5.1, `lmock_update_mock` can fail with error 1055 from LMock's
`Implement When VIs.vi` when two or more methods are new to the interface. The
mock is then half updated: restore its folder from source control.

LMock 1.5.1 and later compare the methods by file name, so a method whose
terminals changed keeps its old connector pane in the mock. Remove the method
and its `When` VI from the mock class, then update the mock.

After a right-click Update Mock in the IDE, the project tree shows `old_`
VIs that are not on disk, until the project is reloaded (LMock).
