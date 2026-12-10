#!/usr/bin/env bash
# Save every VI and control in a folder for a previous LabVIEW version, in
# place, with source/Release/Save For Previous.vi (docs/save-for-previous.md).
# Runs inside nationalinstruments/labview:<year>-linux:
#   save-for-previous.sh <repo root> <folder> [version, default 20.0]
set -euo pipefail

root="$1"
folder="$2"
version="${3:-20.0}"
lv="/usr/local/natinst/LabVIEW-${LV_YEAR:-2026}-64/labviewprofull"

mapfile -t files < <(find "$folder" -maxdepth 1 -type f \( -name '*.vi' -o -name '*.ctl' \) | sort)
if [ "${#files[@]}" -eq 0 ]; then
  echo "no .vi or .ctl in $folder" >&2
  exit 1
fi
echo "Saving ${#files[@]} files in $folder for LabVIEW $version"

# -Headless must be the last argument on Linux.
set +e
LabVIEWCLI -LogToConsole TRUE -OperationName RunVI \
  -VIPath "$root/source/Release/Save For Previous.vi" \
  -LabVIEWPath "$lv" \
  "$version" "${files[@]}" \
  -Headless
rc=$?
set -e
echo "LabVIEWCLI exit code: $rc"
exit $rc
