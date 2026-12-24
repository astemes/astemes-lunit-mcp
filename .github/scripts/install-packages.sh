#!/usr/bin/env bash
# Install VIPM and the packages the scripting VIs call (docs/install.md) in a
# LabVIEW Linux container, as root:
#   install-packages.sh
# The caller commits the container to an image: LabVIEWCLI does not reliably
# connect to LabVIEW in a container where VIPM's headless LabVIEW has run.
set -euo pipefail

VIPM_DEB_URL="${VIPM_DEB_URL:-https://traffic.libsyn.com/secure/jkinc/vipm_26.3.0-3954_amd64.deb}"
year="${LV_YEAR:-2026}"
lv="/usr/local/natinst/LabVIEW-${year}-64"
packages=(astemes_lib_lunit astemes_lib_lunit_parameterized_add_on astemes_lib_lmock jdp_science_jsontext)

export DEBIAN_FRONTEND=noninteractive
apt-get update -qq
apt-get install -y -qq --no-install-recommends ca-certificates curl unzip xvfb procps >/dev/null
curl -fsSL --retry 3 -o /tmp/vipm.deb "$VIPM_DEB_URL"
dpkg -i /tmp/vipm.deb >/dev/null || apt-get install -f -y -qq --no-install-recommends >/dev/null
rm -f /tmp/vipm.deb
vipm --version

export VIPM_NONINTERACTIVE=1 VIPM_ASSUME_YES=1 NO_COLOR=1 CI=true
export VIPM_TIMEOUT=900 VIPM_DESKTOP_LIVELINESS_TIMEOUT=900
# VIPM's desktop engine cannot finish its startup handshake with this set.
unset LV_RTE_HEADLESS
export DISPLAY=:99
Xvfb "$DISPLAY" -screen 0 1280x720x24 -ac +extension GLX +render -noreset >/tmp/xvfb.log 2>&1 &
mkdir -p /tmp/natinst
echo "1" > /tmp/natinst/LVContainer.txt
bin="$lv/labview"
[ -x "$bin" ] || bin="$lv/labviewprofull"
"$bin" --headless >/tmp/labview-headless.log 2>&1 &

vipm refresh --force || echo "vipm refresh failed; continuing"
vipm --labview-version "$year" --labview-bitness 64 install "${packages[@]}"

# vipm sometimes crashes (exit 139) when it lists right after an install.
installed=""
for try in 1 2 3; do
  installed="$(vipm --labview-version "$year" --labview-bitness 64 list --installed)" && break
  echo "vipm list failed (try $try)" >&2
  sleep 5
done
echo "$installed"
for p in "${packages[@]}"; do
  grep -q "$p" <<<"$installed" || { echo "$p is not installed" >&2; exit 1; }
done

pkill -f "$lv/labview" || true
pkill -f vipm || true
pkill Xvfb || true
sleep 3
