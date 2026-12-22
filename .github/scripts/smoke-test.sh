#!/usr/bin/env bash
# Start the scripting VIs in LabVIEW on a copy of fixture A and check that
# they answer (smoke_test.py). Runs inside a LabVIEW Linux container with the
# packages installed (install-packages.sh):
#   smoke-test.sh <repo root>
set -euo pipefail

root="$1"
lv="/usr/local/natinst/LabVIEW-${LV_YEAR:-2026}-64/labviewprofull"
port=41731

# LabVIEW saves into the project, so never the fixture itself.
work="$(mktemp -d)"
cp -r "$root/fixtures/Temperature Converter" "$root/source" "$work/"
project="$work/Temperature Converter/Temperature Converter.lvproj"

# Returns once the server is ready, and fails when it cannot start.
# -Headless must be the last argument on Linux.
started=0
timeout 300 LabVIEWCLI -LogToConsole TRUE -OperationName RunVI \
  -VIPath "$work/source/Scripting/Start LUnit MCP Server.vi" \
  -LabVIEWPath "$lv" \
  "$project" "$port" 0 \
  -Headless >"$work/cli.log" 2>&1 || started=$?

if [ "$started" != 0 ] ||
  ! PYTHONPATH="$root/server/src" timeout 600 python3 "$root/.github/scripts/smoke_test.py" "$project" "$port"; then
  echo "--- LabVIEWCLI, exit code $started" >&2
  cat "$work/cli.log" >&2
  exit 1
fi
