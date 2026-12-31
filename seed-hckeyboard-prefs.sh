#!/usr/bin/env bash
# SPDX-FileCopyrightText: 2026 The HC600S LineageOS Port Contributors
# SPDX-License-Identifier: Apache-2.0
#
# Seed HC keyboard helper SharedPreferences on a fresh Lineage install.
# Requires: adb connected, adb root available (Lineage userdebug builds).
#
# The stock helper (com.hc.hckeyboardhelper) needs these prefs to enable the
# scanner on a fresh /data:
#   isOpenHelper=true, dataOutPutModule=2 (broadcast + edit),
#   barcodeAction=android.scanservice.action.UPLOAD_BARCODE_DATA,
#   barcodeName=barcode, isOpenN1=true, isOpen965=true, isOpenSE965=true,
#   openEnter=true, openSound=true, openKeyUpStopScan=true,
#   isOpenKeyLeftBroadCast=true, isOpenKeyRightEdit=true, isOpenUHF=false.
set -euo pipefail

PKG="com.hc.hckeyboardhelper"
XML_LOCAL="$(mktemp)"
trap 'rm -f "$XML_LOCAL"' EXIT

cat > "$XML_LOCAL" <<'EOF'
<?xml version='1.0' encoding='utf-8' standalone='yes' ?>
<map>
    <boolean name="isOpen965" value="true" />
    <boolean name="isOpenCm60" value="false" />
    <boolean name="openSound" value="true" />
    <boolean name="openKeyUpStopScan" value="true" />
    <int name="dataOutPutModule" value="2" />
    <boolean name="isOpenN1" value="true" />
    <boolean name="isOpenKeyRightEdit" value="true" />
    <boolean name="isOpenKeyLeftBroadCast" value="true" />
    <string name="barcodeName">barcode</string>
    <boolean name="uhfHandScan" value="true" />
    <boolean name="uhfLeftScan" value="true" />
    <boolean name="uhfScanContinue" value="true" />
    <boolean name="openEnter" value="true" />
    <boolean name="isOpenHelper" value="true" />
    <string name="barcodeAction">android.scanservice.action.UPLOAD_BARCODE_DATA</string>
    <boolean name="isOpenUHF" value="false" />
    <boolean name="isOpenSE965" value="true" />
</map>
EOF

adb root >/dev/null 2>&1 || true
adb wait-for-device
UID_GID="$(adb shell stat -c '%u:%g' /data/data/$PKG | tr -d '\r')"
adb push "$XML_LOCAL" /data/local/tmp/hcKeyBoard.xml >/dev/null
adb shell "mkdir -p /data/data/$PKG/shared_prefs && cp /data/local/tmp/hcKeyBoard.xml /data/data/$PKG/shared_prefs/hcKeyBoard.xml && chown $UID_GID /data/data/$PKG/shared_prefs/hcKeyBoard.xml && chmod 0660 /data/data/$PKG/shared_prefs/hcKeyBoard.xml && restorecon -RF /data/data/$PKG/shared_prefs && rm -f /data/local/tmp/hcKeyBoard.xml"
echo "seeded $PKG prefs ($UID_GID)"
