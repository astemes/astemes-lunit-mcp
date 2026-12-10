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
1031 ("differs between being required or optional"). The LabVIEW MCP
plugin's generator refuses a new VI with no required input, so generate it
once with the input required, then regenerate with it recommended (the VI
then exists and the rule does not apply).

## In the release workflow

`.github/scripts/save-for-previous.sh`, run in
`nationalinstruments/labview:2026q3-linux` (headless, no licence needed)
with the checkout mounted, passes every `.vi` and `.ctl` in
`source/Scripting/`. `.github/scripts/lv_version.py --expect 20.0` then
reads each file's `vers` block and fails the release if any file is not
saved for 20.0. The image must be the LabVIEW 2026 release the VIs were
saved with, or newer.

## Measured 2026-12-05

- In the container, all 31 files saved with code 0 in a few seconds, and
  `lv_version.py` read 20.0.0 from every one.
- LUnit, LMock and JSONtext are not in the container. The VIs that call
  them still save, and keep their links: `Start LUnit MCP Server.vi` from
  the saved set started `LUnit MCP Server.vi` in LabVIEW 2020 32-bit (with
  the packages installed) and answered `ping`. The server VI calls 18 of
  the scripting VIs statically, so their hierarchy, including the vi.lib
  packages, loaded and was executable in 2020.
