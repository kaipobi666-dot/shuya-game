#!/usr/bin/env node
/* 在 AndroidManifest.xml 加入 AdMob App ID（APPLICATION_ID）。
   用法：node scripts/patch-android-manifest.js [AndroidManifest.xml 路徑]
   預設路徑：android/app/src/main/AndroidManifest.xml
   下面是 Android 的正式 AdMob App ID（iOS 的在 Info.plist，不要混用）。
   已存在 APPLICATION_ID 時不會覆蓋。
   冪等：重複執行不會重複插入。 */
const fs = require('fs');
const path = require('path');

const projectDir = path.resolve(__dirname, '..');
let manifestArg = process.argv[2];
let manifestPath;
if (!manifestArg) {
  manifestPath = path.join(projectDir, 'android', 'app', 'src', 'main', 'AndroidManifest.xml');
} else {
  const resolved = path.resolve(projectDir, manifestArg);
  // workflow passes the android/ directory; accept a directory or a file path
  manifestPath = (manifestArg === 'android' || (fs.existsSync(resolved) && fs.statSync(resolved).isDirectory()))
    ? path.join(resolved, 'app', 'src', 'main', 'AndroidManifest.xml')
    : resolved;
}

/* Android 正式 App ID。絕對不要編造 ca-app-pub ID。 */
const ANDROID_APP_ID = 'ca-app-pub-6187255672771396~9372570789';
const META_NAME = 'com.google.android.gms.ads.APPLICATION_ID';

function fail(msg) { console.error('[patch-manifest] 失敗：' + msg); process.exit(1); }

if (!fs.existsSync(manifestPath)) fail('找不到 AndroidManifest.xml：' + manifestPath);
let xml = fs.readFileSync(manifestPath, 'utf8');

// 已有 App ID 時不要覆蓋
const existing = xml.match(new RegExp('android:name="' + META_NAME.replace(/\./g, '\\.') + '"\\s+android:value="([^"]+)"'));
if (existing) {
  if (existing[1] === ANDROID_APP_ID) {
    console.log('[patch-manifest] APPLICATION_ID 已存在，不需重複插入。');
  } else {
    console.log('[patch-manifest] 已有不同的 APPLICATION_ID，不覆蓋：' + existing[1]);
  }
  process.exit(0);
}

const tag = '        <!-- AdMob App ID（Android 正式 ID） -->\n'
  + '        <meta-data android:name="' + META_NAME + '" android:value="' + ANDROID_APP_ID + '" />\n';
if (!xml.includes('</application>')) fail('AndroidManifest.xml 沒有 </application>，無法插入。');
xml = xml.replace('</application>', tag + '    </application>');
fs.writeFileSync(manifestPath, xml, 'utf8');
console.log('[patch-manifest] 已加入 AdMob APPLICATION_ID。');
