# Mocks (LMock)

Spike 02, WP 6. Tests must not touch hardware, files, the network or the
command line. The code under test gets its I/O through a class or interface
(dependency injection, in its constructor or as a VI input), and the test
passes in an LMock mock of it. See lmock.astemes.com and the LMock repository.

## `lmock_create_mock(project, interface, mock_name, folder, project_folder)`

Generates the mock with LMock's own generator, what the right-click
**Mock...** menu does, without the dialog.

- `interface`: the `.lvclass` (class or interface) to mock.
- `mock_name`: default `Mock <interface name>`.
- `folder`: the disk folder the mock's folder goes into; default the parent
  of the interface's folder (a sibling folder, as in LMock's examples).
- `project_folder`: default the virtual folder that holds most `Mock ...`
  classes, else `<test folder>/Test Doubles`.

**Checks before anything is written:** the interface is a `.lvclass` file;
the name is a valid file name; the mock's folder does **not** exist; the
base folder exists; the server is not running in another project.

**Result:** the mock class path, the project folder and the created files.

## `lmock_update_mock(project, mock)`

Regenerates a mock after its interface changed: a method added, removed or
with other terminals. It is LMock's right-click Update Mock, without the
active project and without a dialog (Spike 04 WP 2,
[lmock-update-in-project.md](lmock-update-in-project.md)).

- Checks before anything is written: `mock` is a `.lvclass` in the project
  and inherits LMock's `Mock.lvclass`.
- Server command `update_mock` calls `Update Mock.vi`, which opens the
  project, calls `LMock Mock Class Updater.lvclass:LMock Update Mock Class
  In Project.vi` from vi.lib (LMock 1.4.18 or later: 1.4.17 keeps the mock
  in its project folder, 1.4.18 saves the result without temporary links)
  and saves the project.
- It calls the installed LMock, never the LMock source: the source
  generator would make the mock inherit the source copy of `Mock.lvclass`.
- Returns the mock's member VIs and the files added to and removed from
  the mock's folder. Tests that use a removed method stay broken; the agent
  fixes them after.
- After LMock's update, `Update Mock.vi` saves the mock class (LMock
  moves the new VIs out of its temporary folder with `Save.Instrument`
  and leaves the `.lvclass` unsaved, so its members point into the
  temporary folder). Until LMock 1.4.17 it also moved the mock back into
  its virtual folder (older LMock re-added it under My Computer); that
  workaround is gone (spike 04 WP 8 item 3).

Measured 2026-11-30, LMock 1.4.16.17, scratch copies of the Serial Driver
example, LabVIEW 2026:

| Change | Result |
| --- | --- |
| none (mock regenerated as it is) | 12.7 s; 5 members as before, still in `Tests/Test Doubles`; 7 of 7 tests pass, also after a LabVIEW restart |
| `Flush.vi` added to `Serial.lvclass` | mock gains `Flush.vi` and `When Flush.vi`, both executable; folder kept. The tests stay broken, because `Simulated Serial` and `Serial Logging Decorator` must override the new method too (that is the code's change, not the mock's) |

A server running in another project is refused before anything is
written (server 0.8, docs/server.md). The tool also refuses when the
installed LMock has no `LMock Save Updated Mock.vi` (LMock before 1.4.18).

Measured 2026-12-01, LMock 1.4.17.15 from CI, server 0.9 (no folder
move), fresh copies of the Serial Driver example: `lmock_update_mock`
keeps Mock Serial in `Tests/Test Doubles`, its member URLs point into
`Mock Serial/`, and 7 of 7 tests pass. The mock's five VIs and six test
VIs still hold `lvtemporary_` as text (below).

**Fixed fault (spike 05 WP 0):** with LMock 1.4.17 the test VIs and the
mock's VIs were saved linking to the temporary class
(`lvtemporary_<n>.lvclass`, left in `%TEMP%`); a moved copy in a fresh
LabVIEW had the mock tests BROKEN. LMock 1.4.18 saves the mock and its
callers after the update and deletes its temporary folder
(`Save Updated Mock.vi`), and the MCP requires it. Measured 2026-12-01,
LMock 1.4.18.15: update, 7 of 7 pass, no file names a temporary class, no
folder left; moved copy in a fresh LabVIEW, 7 of 7 pass. Details in
docs/spike-05-plan.md WP 0 and docs/lmock-update-in-project.md.


## `Create Mock.vi`

Inputs: `Interface Path`, `Mock Class Path`, `Project Path`, `Project
Folder`, `error in`. Outputs: `Report` (created files, one per line), `error
out`.

1. `Create Folder` for the mock's folder.
2. `LMock Mock Class Generator.lvclass:LMock Generate Mock Class.vi`
   (Source Class Path, Destination Class Path, Add to lvproj? = false).
3. `Project:Open`, `Find Project Folder.vi`, `AddItem` (Type `LVClass`),
   `{LV.Project} Save`.

The generator's own `Add to lvproj?` adds to the *active* project, which in
the server's application instance is not reliable, so we add it ourselves.

## Measured (2026-11-29, copy of LMock's Serial Driver example)

- Mock of `Serial.lvclass` created as `Mock Serial Two`: the same six files as
  the shipped `Mock Serial` (`Create`, `Read`, `Write`, `When Read`, `When
  Write`, the class), added under `Tests/Test Doubles` next to the shipped
  mocks.
- A plain test method calling `Mock Serial Two.lvclass:Create.vi`,
  `LMock.lvlib:One.vi` (instance `One Identical Inputs.vi`), the mock's
  `Write.vi` (records the expected call), `Driver.lvclass:Create/Read
  Voltage/Destroy` and `LMock Verifier.lvclass:Verify.vi` was generated,
  finished with `lunit_add_test_method` and passed.
- **The generator shows an error dialog when the destination folder is
  missing** (error 7 in `LMock Create Class`), and the dialog blocks the
  server until a human closes it. The generator VIs have automatic error
  handling. That is why `Create Mock.vi` creates the folder first and the
  tool refuses an existing one. Any other error inside the generator would
  also show a dialog; keep the checks in Python ahead of the call.

## How a test uses a mock

From LMock's Serial Driver example (`Driver Test.lvclass`):

1. `Mock <X>.lvclass:Create.vi`.
2. Expected calls: `LMock.lvlib:One.vi` (or another count) with a comparator
   instance (`One Identical Inputs.vi`), then call the mock's method with the
   expected inputs. Canned outputs: the mock's `When <method>.vi`.
3. Create the code under test with the mock, call it, destroy it.
4. `LMock Verifier.lvclass:Verify.vi` (LUnit Test Case In, Mock,
   Description) records the result in the test.

## Open

- The IDE tree shows `old_` VIs after a right-click Update Mock until the
  project is reloaded (LMock, not addressed).
