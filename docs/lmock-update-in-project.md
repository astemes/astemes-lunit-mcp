# LMock: Update Mock Class In Project.vi

The non-interactive mock update that `lmock_update_mock` calls
([mocks.md](mocks.md)). The VIs are members of LMock's `Mock Class
Updater.lvclass` (`source/Scripting/Mock Class Updater/` in astemes-lmock)
and ship with LMock 1.4.18 and later. This page describes LMock 1.4.18 to
1.5.0, which generate the mock again and substitute it. LMock 1.5.1 and later
keep the interface below, but add the missing methods to the mock and remove
the obsolete ones in place; that updater is maintained in the LMock
repository. The AIXML of the VIs described here is kept in
`source/LMock/aixml/` of this repository; the VIs are generated from it into
the LMock repository with the LabVIEW MCP plugin and saved back to LabVIEW
2020 before an LMock release.

## Why

`Update Mock Class.vi` (the right-click menu) finds the mock through
`Application:Project:Active Project`. In the application instance of a
project that a tool opened with `Project:Open` (no project window in
front), `Project:Active Project` answers error 1055, so the updater cannot
find the mock. A tool (the LUnit MCP server, a CI script) needs an update
that takes the project as an input and returns its errors.

## Interface

`Mock Class Updater.lvclass:Update Mock Class In Project.vi`, public,
pane 4815:

| Pane | Terminal | Type |
| --- | --- | --- |
| 11 | Project | `ref{LV.Project}`, the project that holds the mock |
| 10 | Mock Class Path | path of the mock's `.lvclass` |
| 8 | error in (no error) | error |
| 0 | error out | error |

It does what `Update Mock Class.vi` does, in the same order, with the given
project wherever that VI reads the active project:

1. Read the `Owner` of the mock's project item (`Find In Project
   Recursively.vi`): the virtual folder or library the mock goes back into.
2. `Disconnect from Library In Project.vi` (Project, Mock Class Path).
3. `Find Parent Interface.vi`, `Generate Unique Temporary Class Path.vi`,
   `Generate Mock Class.vi` (Add to lvproj? false), `Categorize lvclass and
   other files.vi`.
4. `Substitute Class In Project.vi` (Project, Class to Replace, New Class).
5. `Add Back to Project In Project.vi` (Project, Path, Folder or owning
   library).
6. `Move VIs.vi`.
7. `Save Updated Mock.vi`.

Errors go to `error out`; nothing is shown. The VI neither closes nor saves
the project, and no VI in the chain closes the Project reference: it belongs
to the caller.

## Private members

Variants of the right-click updater's private VIs with a `Project` input
(`ref{LV.Project}`) in place of the `Project:Active Project` property:

| VI | Variant of | Project pane |
| --- | --- | --- |
| `Get lvclass Ref in Project.vi` | `Get lvclass Ref in Active Project.vi` | 10 |
| `Substitute Class In Project.vi` | `Substitute Class.vi` (calls the VI above) | 9 |
| `Disconnect from Library In Project.vi` | `Disconnect from Library.vi` | 10 |
| `Add Back to Project In Project.vi` | `Add Back to Project.vi` | 9 |

Shared by both updaters:

| VI | Inputs | Does |
| --- | --- | --- |
| `Add Back to Project.vi` / `... In Project.vi` | Path, Folder | Adds the regenerated class to the folder (or owning library) the mock came from |
| `Generate Unique Temporary Class Path.vi` | error in | A While Loop around `Generate Temporary File Path.vi` and `Create Folder` that skips a name whose folder exists (error 10), at most 20 tries; output `appended path`, the `.lvclass` path in the new folder |
| `Save Updated Mock.vi` | Mock Class Path, Temporary Class Path, Moved VIs (the temporary class's VIs, `Other Files`), error in | `LVClass.Open` and `Save` of the mock class; for each moved VI, the VI of that name in the mock's folder: `Save.Instrument`, then `Save.Instrument` of each VI in `Callers' Names`; then `Delete` (entire hierarchy) of the temporary folder, whose error is cleared |

`Save Updated Mock.vi` is needed because the update is right in memory but
not on disk: `Substitute Class` saves the callers while the new class still
has its temporary name, `Move VIs.vi` saves the new VIs before the rename,
and the mock's `.lvclass` on disk lists members in the temporary folder.
Without it, tests break as soon as that folder is out of reach. It saves no
file that the update did not already write.

The right-click menu's error dialog lives in the project provider
(`Item_OnCommand.vi`), not in `Generate Mock Class.vi` or `Update Mock
Class.vi`.

## Regenerating these VIs

- Before regenerating an existing public VI, read its connector pane on the
  committed copy (`lvai_connector_pane`) and keep every terminal on its
  slot; afterwards read it again and open each caller. `Update Mock
  Class.vi` has `Mock Class Path` on conIdx 11 (top left, pattern 4815);
  the right-click provider is wired to that slot, and `lvai_exec_state` on
  the caller does not catch a moved terminal.
- LabVIEW answers 1357 when regenerating a member the class lists, and a VI
  converted with the class not in memory is written without its class.
  Remove the member with `Remove Class Members.vi`, generate with
  `LMock.lvproj` open, and add it back to the class's `Private` folder.
