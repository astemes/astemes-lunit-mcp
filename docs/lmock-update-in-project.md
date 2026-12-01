# Update Mock Class In Project.vi (non-interactive update)

Spike 04 WP 2. The VIs live in astemes-lmock (branch
`non-interactive-update`, `source/Scripting/Mock Class Updater/`), because
they must be members of `Mock Class Updater.lvclass`; their spec and AIXML
live here (`source/LMock/aixml/`), so LMock's own scripting stays as it is.

Regenerate a mock class after its interface changed, without the IDE's
active project and without a dialog, so that a tool (the LUnit MCP server,
a CI script) can call it in the application instance of the project it
opened.

## Why

`Update Mock Class.vi` (the right-click menu) finds the mock through
`Application:Project:Active Project` in three places and ends in
`Simple Error Handler.vi`. Measured 2026-11-30 in LabVIEW 2026: in the
application instance of a project that a tool opened with `Project:Open`
(no project window in front), `Project:Active Project` answers error 1055,
so the updater cannot find the mock, and its error dialog would block the
caller.

## Interface

`Mock Class Updater.lvclass:Update Mock Class In Project.vi`, public,
pane 4815:

| Pane | Terminal | Type |
| --- | --- | --- |
| 11 | Project | `ref{LV.Project}`, the project that holds the mock |
| 10 | Mock Class Path | path of the mock's `.lvclass` |
| 8 | error in (no error) | error |
| 0 | error out | error |

It does what `Update Mock Class.vi` does, in the same order, with the
given project wherever the old one read the active project:

1. `Disconnect from Library In Project.vi` (Project, Mock Class Path).
2. `Find Parent Interface.vi`, `Generate Temporary Class Path.vi`,
   `Generate Mock Class.vi` (Add to lvproj? false), `Categorize lvclass and
   other files.vi`, as today.
3. `Substitute Class In Project.vi` (Project, Class to Replace, New Class).
4. `Add New to Project In Project.vi` (Project, Path, Owning Library).
5. `Move VIs.vi`, as today.
6. No `Simple Error Handler.vi`: the error goes to `error out`.

Errors are returned, nothing is shown. The project is not closed and not
saved by the VI (the caller decides).
No VI in the chain closes the Project reference: it belongs to the
caller. (The copies first kept the old `Close Reference` of the project
in `Disconnect from Library In Project.vi` and `Add New to Project In
Project.vi`; measured 2026-11-30, `Substitute Class In Project.vi` then
answered error 1055 on the closed reference.)

## New private members

Copies of today's private VIs with a `Project` input (`ref{LV.Project}`)
in place of the `Project:Active Project` property:

| New VI | Copy of | Project pane |
| --- | --- | --- |
| `Get lvclass Ref in Project.vi` | `Get lvclass Ref in Active Project.vi` | 10 |
| `Substitute Class In Project.vi` | `Substitute Class.vi` (calls the VI above) | 9 |
| `Disconnect from Library In Project.vi` | `Disconnect from Library.vi` | 10 |
| `Add New to Project In Project.vi` | `Add New to Project.vi` | 9 |

The existing VIs and `Update Mock Class.vi` are not changed, so the
right-click menu behaves as before.

## Dialogs

Anton moved `Simple Error Handler.vi` out of `Generate Mock Class.vi` and
`Update Mock Class.vi` into the project provider (right-click menu),
2026-11-30; checked from the exports: neither VI calls it any more, and the
generator's terminals are unchanged.

## Source

The AIXML of the new VIs is in `source/LMock/aixml/` of this repository; the
VIs are generated from it into the LMock repository with the LabVIEW MCP plugin (LabVIEW 2026) and must be
saved back to LabVIEW 2020 before a release.

## Status (2026-11-30)

- All five VIs are members of `Mock Class Updater.lvclass`, saved in
  LabVIEW 2020, on the LMock branch `non-interactive-update`.
- Released locally as LMock 1.4.16.17 (built with the CI's LabVIEWCLI
  steps, installed with the VIPM CLI in LabVIEW 2020 and 2026).
- Called by the LUnit MCP server's `lmock_update_mock` (docs/mocks.md),
  measured on the Serial Driver example.
- Behaviour to know about, kept as in the right-click update: the mock
  class is left unsaved and is re-added under My Computer; the caller
  saves it and moves it back (`Update Mock.vi` does both).

## Keeping the project folder (2026-12-01)

The update used to re-add a mock that is not in a library under My
Computer. `Update Mock Class.vi` and `Update Mock Class In Project.vi` now
read the `Owner` of the mock's project item (found with `Find In Project
Recursively.vi`) before the update, and pass it as `Folder` to `Add Back to
Project.vi` / `Add Back to Project In Project.vi`, which add the class
there; with an owning library the library is used, as before. LMock branch
`update-keeps-folder`, merged and released by CI as LMock 1.4.17.15
(2026-12-01). Measured with that package on a fresh copy of the Serial
Driver example: `update_mock` keeps Mock Serial in `Tests/Test Doubles`,
member URLs point into `Mock Serial/`, 7 of 7 tests pass (11 VIs still
hold `lvtemporary_` as text, as before; docs/mocks.md). The
LUnit MCP's `Update Mock.vi` no longer moves the mock; it still saves the
class.

## Saving the result and cleaning up (2026-12-01, spike 05 WP 0)

Measured with a probe in the project's application instance (LMock
1.4.17, Serial Driver example): after the update everything **in memory**
is right (the test VIs call `Mock Serial.lvclass:Create.vi`, the old class
is `Old Mock Serial.lvclass`, nothing in memory is named `lvtemporary_`),
but the **files** are not. `Substitute Class` saves the callers while the
new class still has its temporary name, `Move VIs.vi` saves the new VIs
before the rename, and the mock's `.lvclass` on disk lists members in
`%TEMP%\lvtemporary_<n>\`. The temporary folder is never deleted. In the
IDE a Save All repairs most of it; a scripted caller (and a user who
closes without saving) is left with tests that break as soon as the
leftover folder is out of reach (a moved copy: 6 of 7 BROKEN).
Separately, `Generate Temporary Class Path.vi` only checks that the
`.lvclass` file name is unique, and stopped an update with error 10 when a
leftover folder of the same name existed.

Two new private members of `Mock Class Updater.lvclass`, called from both
`Update Mock Class.vi` and `Update Mock Class In Project.vi`:

| VI | Inputs | Does |
| --- | --- | --- |
| `Generate Unique Temporary Class Path.vi` | error in | replaces `Generate Temporary Class Path.vi`: a While Loop around `Generate Temporary File Path.vi` and `Create Folder` that skips a name whose folder exists (error 10), at most 20 tries; output `appended path`, the `.lvclass` path in the new folder |
| `Save Updated Mock.vi` | Mock Class Path, Temporary Class Path, Moved VIs (the temporary class's VIs, `Other Files`), error in | last step: `LVClass.Open` and `Save` of the mock class; for each moved VI, the VI of that name in the mock's folder: `Save.Instrument`, then `Save.Instrument` of each VI in `Callers' Names`; then `Delete` (entire hierarchy) of the temporary folder, whose error is cleared |

Measured before regenerating LMock, with a loose copy of `Save Updated
Mock.vi` run after the 1.4.17 update in the project instance: no test VI
names the temporary class any more (the mock's VIs keep only
`_ni_LastKnownOwningLVClassCluster`, LabVIEW's history tag, harmless), and
a moved copy of the project with the temporary folder deleted passes 7 of
7 in a fresh LabVIEW.

Saving the callers is what the update already did once (`Substitute
Class`), so it saves no file the update did not already write.

Regenerating a class member that already exists: LabVIEW answers 1357 while
the class lists the member, and a VI converted with the class not in memory
is written without its class. New names (`Add Back to Project...`) were
generated loose and added to the `Private` folder with the plugin's
`lvai_add_one_to_library.vi` helper (AddItem on the folder); the two
public `Update Mock Class` VIs were removed with `Remove Class Members.vi`,
generated with `LMock.lvproj` open, and added back the same way.

Released in LMock 1.4.18.15 and measured 2026-12-01 through `lmock_update_mock` on a fresh copy of the installed Serial Driver example: 7 of 7 pass, no file names a temporary class, no `lvtemporary_` folder left; moved two folders deeper and run in a fresh LabVIEW, 7 of 7 pass.

**Connector pane fault (found by Anton after 1.4.18, 2026-12-01).** The AIXML of `Update Mock Class.vi` had `Mock Class Path` on conIdx 10, while the original VI has it on 11 (top left, pattern 4815). Regenerating moved the terminal, and the right-click project provider (`Item_OnCommand.vi`), wired to slot 11, broke. `lvai_exec_state` on the caller had said executable, so it does not catch this. Anton fixed the VI in LMock; the AIXML here now has conIdx 11. Rule: before regenerating an existing public VI, measure its pane (`lvai_connector_pane` on the committed copy) and keep every terminal on its slot; afterwards measure again and open each caller.
