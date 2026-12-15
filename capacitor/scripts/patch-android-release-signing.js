#!/usr/bin/env node
/* 在 android/app/build.gradle 加入 release 簽名設定（給 bundleRelease 用）。
   用法：node scripts/patch-android-release-signing.js [app/build.gradle 路徑]
   預設路徑：android/app/build.gradle
   簽名資訊來自環境變數（由 GitHub Actions 從 secrets 注入）：
     KEYSTORE_FILE      金鑰庫檔案路徑（預設 shuya-release.keystore，相對於 android/app/）
     KEYSTORE_PASSWORD  金鑰庫密碼
     KEY_ALIAS          金鑰別名
     KEY_PASSWORD       金鑰密碼
   冪等：已有 signingConfigs.release 時不重複插入。沒有設定環境變數時，
   bundleRelease 會在 Gradle 階段報錯（這是預期的：沒有金鑰就不能簽名）。 */
const fs = require('fs');
const path = require('path');

const projectDir = path.resolve(__dirname, '..');
const gradlePath = path.resolve(process.argv[2] || path.join(projectDir, 'android', 'app', 'build.gradle'));

function fail(msg) { console.error('[patch-signing] 失敗：' + msg); process.exit(1); }

if (!fs.existsSync(gradlePath)) fail('找不到 app/build.gradle：' + gradlePath);
let g = fs.readFileSync(gradlePath, 'utf8');

if (g.includes('signingConfigs') && g.includes('signingConfig signingConfigs.release')) {
  console.log('[patch-signing] release 簽名設定已存在，不需重複插入。');
  process.exit(0);
}

const signingBlock = '    signingConfigs {\n'
  + '        release {\n'
  + "            storeFile file(System.getenv('KEYSTORE_FILE') ?: 'shuya-release.keystore')\n"
  + "            storePassword System.getenv('KEYSTORE_PASSWORD')\n"
  + "            keyAlias System.getenv('KEY_ALIAS')\n"
  + "            keyPassword System.getenv('KEY_PASSWORD')\n"
  + '        }\n'
  + '    }\n';

if (!g.includes('    buildTypes {')) fail('app/build.gradle 找不到 "    buildTypes {"，結構可能已變，停止。');
g = g.replace('    buildTypes {', signingBlock + '    buildTypes {');

const minifyLine = g.includes('            minifyEnabled true') ? '            minifyEnabled true' : '            minifyEnabled false';
if (!g.includes(minifyLine)) fail('app/build.gradle 找不到 release 的 minifyEnabled，結構可能已變，停止。');
g = g.replace(minifyLine, '            signingConfig signingConfigs.release\n' + minifyLine);

fs.writeFileSync(gradlePath, g, 'utf8');
console.log('[patch-signing] 已加入 release 簽名設定（讀取 KEYSTORE_FILE / KEYSTORE_PASSWORD / KEY_ALIAS / KEY_PASSWORD）。');
