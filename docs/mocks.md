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

- `lmock_update_mock` (LMock's Mock Class Updater, after the interface
  changed) is not wrapped yet.
