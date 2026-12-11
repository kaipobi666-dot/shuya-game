#!/usr/bin/env node
/* 在 AndroidManifest.xml 加入 AdMob App ID（APPLICATION_ID）。
   用法：node scripts/patch-android-manifest.js [AndroidManifest.xml 路徑]
   預設路徑：android/app/src/main/AndroidManifest.xml
   現況是佔位符 ID；拿到真的 ca-app-pub App ID 後，把下面 PLACEHOLDER
   換成真值再跑一次即可（已存在真值時不會覆蓋）。
   冪等：重複執行不會重複插入。 */
const fs = require('fs');
const path = require('path');

const projectDir = path.resolve(__dirname, '..');
const manifestPath = path.resolve(process.argv[2] || path.join(projectDir, 'android', 'app', 'src', 'main', 'AndroidManifest.xml'));

/* 佔位符：絕對不要編造真的 ca-app-pub ID。 */
const PLACEHOLDER_APP_ID = 'ca-app-pub-XXXXXXXXXXXXXXXX~YYYYYYYYYY';
const META_NAME = 'com.google.android.gms.ads.APPLICATION_ID';

function fail(msg) { console.error('[patch-manifest] 失敗：' + msg); process.exit(1); }

if (!fs.existsSync(manifestPath)) fail('找不到 AndroidManifest.xml：' + manifestPath);
let xml = fs.readFileSync(manifestPath, 'utf8');

// 已有 App ID 時不要覆蓋（佔位符或真值都一樣）
const existing = xml.match(new RegExp('android:name="' + META_NAME.replace(/\./g, '\\.') + '"\\s+android:value="([^"]+)"'));
if (existing) {
  if (existing[1] === PLACEHOLDER_APP_ID) {
    console.log('[patch-manifest] 佔位符已存在，不需重複插入。');
  } else {
    console.log('[patch-manifest] 已有非佔位符的 APPLICATION_ID，不覆蓋：' + existing[1]);
  }
  process.exit(0);
}

const tag = '        <!-- AdMob App ID（佔位符：申請到真的 ca-app-pub ID 後再換掉） -->\n'
  + '        <meta-data android:name="' + META_NAME + '" android:value="' + PLACEHOLDER_APP_ID + '" />\n';
if (!xml.includes('</application>')) fail('AndroidManifest.xml 沒有 </application>，無法插入。');
xml = xml.replace('</application>', tag + '    </application>');
fs.writeFileSync(manifestPath, xml, 'utf8');
console.log('[patch-manifest] 已加入 AdMob APPLICATION_ID 佔位符。');
