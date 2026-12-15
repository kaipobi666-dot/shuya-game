#!/usr/bin/env bash
# Android 模擬器啟動 smoke test（2026-12-15，1.4 實機閃退後建立）
# 用法：bash capacitor/scripts/emulator-smoke.sh <app-release.apk 路徑>
# 判定：安裝成功 + 兩次冷啟動後程序都活著 + 前景 activity 為本 App
#       + logcat 無 FATAL/WorkDatabase 閃退 = PASS
# 產出：emulator-test-output/{verdict.txt,logcat.txt,screenshot*.png,diagnostics.txt}
#
# 2026-12-15 修判定：原用 `dumpsys window windows | grep mCurrentFocus`，
# API 35 該子命令輸出不含 mCurrentFocus（focus 空、程序存活卻判 FAIL）。
# mCurrentFocus/mFocusedApp 在 `dumpsys window`；前景主判定改用
# `dumpsys activity activities` 的 topResumedActivity，兩者任一命中本
# package 即前景 OK，並重試等待啟動完成；仍不命中才判真 FAIL。
set -u

APK="${1:?需要 APK 路徑}"
PKG="org.eu.daizuo.shuya"
ACTIVITY="$PKG/.MainActivity"
OUT="emulator-test-output"
mkdir -p "$OUT"
VERDICT="$OUT/verdict.txt"
DIAG="$OUT/diagnostics.txt"
: > "$VERDICT"
: > "$DIAG"
: > "$OUT/logcat.txt"
FAIL=0
log() { echo "$*" | tee -a "$VERDICT"; }

log "== emulator smoke test =="
log "apk: $APK"
adb wait-for-device
log "device: $(adb shell getprop ro.product.model | tr -d '\r') / Android $(adb shell getprop ro.build.version.release | tr -d '\r') (API $(adb shell getprop ro.build.version.sdk | tr -d '\r'))"

# 喚醒 + 解鎖，避免 keyguard 擋前景判定
adb shell input keyevent 224 >/dev/null 2>&1 || true
adb shell wm dismiss-keyguard >/dev/null 2>&1 || true

if adb install -r "$APK" 2>&1 | tee -a "$VERDICT" | grep -q "Success"; then
  log "install: OK"
else
  log "install: FAIL"
  FAIL=1
fi

foreground_state() {
  # 輸出 topResumedActivity / mCurrentFocus / mFocusedApp 三行證據
  adb shell dumpsys activity activities 2>/dev/null | grep -m1 -E 'topResumedActivity=' | tr -d '\r'
  adb shell dumpsys window 2>/dev/null | grep -m1 -E 'mCurrentFocus=' | tr -d '\r'
  adb shell dumpsys window 2>/dev/null | grep -m1 -E 'mFocusedApp=' | tr -d '\r'
}

launch_and_check() {
  local round="$1"
  adb shell am force-stop "$PKG"
  adb logcat -c
  adb shell am start -W -n "$ACTIVITY" 2>&1 | tee -a "$VERDICT"
  local pid="" state="" ok=0 i
  for i in 1 2 3 4 5 6; do
    sleep 5
    pid="$(adb shell pidof "$PKG" | tr -d '\r')"
    state="$(foreground_state)"
    case "$state" in
      *"$PKG"*) ok=1; break ;;
    esac
    log "launch#$round wait#$i pid=${pid:-none} foreground not yet"
  done
  if [ -n "$pid" ]; then
    log "launch#$round: process alive pid=$pid"
  else
    log "launch#$round: PROCESS DEAD (crashed or exited)"
    FAIL=1
  fi
  log "launch#$round foreground evidence:"
  echo "$state" | tee -a "$VERDICT"
  if [ "$ok" -eq 1 ]; then
    log "launch#$round: foreground OK"
  else
    log "launch#$round: NOT foreground (real fail)"
    FAIL=1
    { echo "== launch#$round dumpsys activity activities (head) =="
      adb shell dumpsys activity activities 2>/dev/null | head -60
      echo "== launch#$round dumpsys window focus lines =="
      adb shell dumpsys window 2>/dev/null | grep -E 'mCurrentFocus|mFocusedApp|mTopFocused' | head -10
    } >> "$DIAG" 2>&1 || true
  fi
  adb exec-out screencap -p > "$OUT/screenshot$round.png" || true
  log "launch#$round screenshot: $(stat -c%s "$OUT/screenshot$round.png" 2>/dev/null || echo 0) bytes"
  { echo "== launch#$round logcat =="; adb logcat -d 2>/dev/null; } >> "$OUT/logcat.txt" || true
}

if [ "$FAIL" -eq 0 ]; then
  launch_and_check 1
  launch_and_check 2
fi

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
