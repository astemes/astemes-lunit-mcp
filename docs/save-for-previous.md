# Save the scripting VIs for LabVIEW 2020 (release step)

The VIs in `source/Scripting/` are generated and saved in LabVIEW 2026,
because the LabVIEW MCP plugin runs only there (CLAUDE.md). They use only
LabVIEW 2020 features. The release workflow saves every VI and control in
`source/Scripting/` for LabVIEW 2020, in place, in a LabVIEW 2026 Linux
container, and commits the result in the release commit. Between releases
`main` holds 2026 files again as soon as a VI is regenerated.

## `source/Release/Save For Previous.vi`

A LabVIEWCLI `RunVI` entry point. It lives outside `source/Scripting/`
so it never saves itself while it runs. Its AIXML is
`source/Release/aixml/Save For Previous.xml`.

```
LabVIEWCLI -OperationName RunVI -VIPath "<this VI>" <version> <file> [<file> ...] -Headless
```

- **Command Line Arguments:** the target version as LabVIEW writes it
  (`20.0` for LabVIEW 2020), then one absolute path per VI or control.
- For each file: Open VI Reference, `Save.For Previous` to the same path
  with the target version, Close Reference. One file's error does not stop
  the others.
- **Output:** one line per file: `name<TAB>code<TAB>source`; code 0 is
  success.
- **Return Code:** the number of files that failed. LabVIEWCLI then exits
  non-zero and the release stops.

Each file is saved on its own, so every shipped file must be named.

The connector pane must match RunVI's type specifier exactly: pattern 4815,
`Command Line Arguments` on conIdx 11, `Output` on 2, `Return Code` on 3,
all **recommended**. A required `Command Line Arguments` fails with error
1031 ("differs between being required or optional").

## In the release workflow

`.github/scripts/save-for-previous.sh`, run in
`nationalinstruments/labview:2026q3-linux` (headless, no licence needed)
with the checkout mounted, passes every `.vi` and `.ctl` in
`source/Scripting/`. `.github/scripts/lv_version.py --expect 20.0` then
reads each file's `vers` block and fails the release if any file is not
saved for 20.0. The image must be the LabVIEW 2026 release the VIs were
saved with, or newer.

LUnit, LMock and JSONtext are not in that container. The VIs that call them
still save and keep their links: the saved set starts and answers `ping` in
LabVIEW 2020 with the packages installed, and the server VI's static
hierarchy, including the vi.lib packages, is executable there.

## Check of the saved VIs

The release then runs the saved VIs, and stops before the commit and the tag
when one of them is broken.

1. `.github/scripts/install-packages.sh` installs VIPM and the packages in a
   second container, without a person, and the container is committed to an
   image. LabVIEWCLI does not reliably connect to LabVIEW in a container
   where VIPM's headless LabVIEW has run, so the check gets a fresh one.
2. `.github/scripts/smoke-test.sh` starts the server on a copy of fixture A.
   `smoke_test.py` then asks for `ping`, checks that every scripting VI is
   executable, reads the cases, runs the tests, makes one case wrong, sees one
   test fail, and puts it back.

The container holds LabVIEW 2026, so the check finds a broken VI, but not a
feature that LabVIEW 2020 lacks. That needs a run in LabVIEW 2020 by hand.
The tools that open the project in the IDE and the mock tools are not part of
the check.

To run the check locally, with Docker on its Linux engine:

```
docker run --name packages -v "${PWD}:/workspace:ro" nationalinstruments/labview:2026q3-linux bash /workspace/.github/scripts/install-packages.sh
docker commit packages labview-packages
docker rm packages
docker run --rm -v "${PWD}:/workspace:ro" labview-packages bash /workspace/.github/scripts/smoke-test.sh /workspace
```
