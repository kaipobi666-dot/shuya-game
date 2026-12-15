#!/usr/bin/env bash
# Android 模擬器啟動 smoke test（2026-12-15，1.4 實機閃退後建立）
# 用法：bash capacitor/scripts/emulator-smoke.sh <app-release.apk 路徑>
# 判定：安裝成功 + 兩次冷啟動後程序都活著 + logcat 無 FATAL/WorkDatabase 閃退 = PASS
# 產出：emulator-test-output/{verdict.txt,logcat.txt,screenshot.png}
set -u

APK="${1:?需要 APK 路徑}"
PKG="org.eu.daizuo.shuya"
ACTIVITY="$PKG/.MainActivity"
OUT="emulator-test-output"
mkdir -p "$OUT"
VERDICT="$OUT/verdict.txt"
: > "$VERDICT"
FAIL=0
log() { echo "$*" | tee -a "$VERDICT"; }

log "== emulator smoke test =="
log "apk: $APK"
adb wait-for-device
log "device: $(adb shell getprop ro.product.model | tr -d '\r') / Android $(adb shell getprop ro.build.version.release | tr -d '\r') (API $(adb shell getprop ro.build.version.sdk | tr -d '\r'))"

if adb install -r "$APK" 2>&1 | tee -a "$VERDICT" | grep -q "Success"; then
  log "install: OK"
else
  log "install: FAIL"
  FAIL=1
fi

launch_and_check() {
  local round="$1"
  adb shell am force-stop "$PKG"
  adb logcat -c
  adb shell am start -W -n "$ACTIVITY" 2>&1 | tee -a "$VERDICT"
  sleep 15
  local pid
  pid="$(adb shell pidof "$PKG" | tr -d '\r')"
  if [ -n "$pid" ]; then
    log "launch#$round: process alive pid=$pid"
  else
    log "launch#$round: PROCESS DEAD (crashed or exited)"
    FAIL=1
  fi
  local focus
  focus="$(adb shell dumpsys window windows 2>/dev/null | grep -m1 'mCurrentFocus' | tr -d '\r')"
  log "launch#$round focus: $focus"
  case "$focus" in
    *"$PKG"*) log "launch#$round: foreground OK" ;;
    *) log "launch#$round: NOT foreground"; FAIL=1 ;;
  esac
}

if [ "$FAIL" -eq 0 ]; then
  launch_and_check 1
  adb exec-out screencap -p > "$OUT/screenshot.png" || true
  launch_and_check 2
fi

adb logcat -d > "$OUT/logcat.txt" 2>/dev/null || true
if grep -qE "FATAL EXCEPTION|Failed to create an instance of androidx.work|StartupException" "$OUT/logcat.txt"; then
  log "logcat: CRASH SIGNATURE FOUND"
  grep -A5 -E "FATAL EXCEPTION|Failed to create an instance of androidx.work|StartupException" "$OUT/logcat.txt" | head -40 | tee -a "$VERDICT"
  FAIL=1
else
  log "logcat: no crash signature"
fi

if [ "$FAIL" -eq 0 ]; then
  log "RESULT: PASS"
else
  log "RESULT: FAIL"
fi
exit "$FAIL"
