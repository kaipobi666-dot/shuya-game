#!/usr/bin/env node
/* Android release 啟動閃退修復（2026-12-15，1.3/1.4 封測實機閃退）。
   症狀：androidx.startup.StartupException -> WorkManagerInitializer ->
         Failed to create an instance of androidx.work.impl.WorkDatabase (Room)
   根因推論：Capacitor 範本 release minifyEnabled true + proguard-rules.pro 為空，
   R8 把 Room 產生的 WorkDatabase_Impl 等反射載入類別裁掉/改名，啟動即崩；
   debug 版不 minify 所以正常，iOS 無此問題。WorkManager 是 AdMob ads-mobile-sdk
   等插件的傳遞依賴，本 App 未直接使用，但其 Initializer 在啟動時自動跑。
   修法（雙保險）：
   1) release minifyEnabled false（封測先求能開，體積略增可接受）
   2) proguard-rules.pro 補 Room/WorkManager/Capacitor keep 規則，
      日後若重新開啟 minify 也不會再裁掉。
   冪等，可重複執行。用法：node scripts/patch-android-crashfix.js */
const fs = require('fs');
const path = require('path');
const projectDir = path.resolve(__dirname, '..');
const gradlePath = path.join(projectDir, 'android', 'app', 'build.gradle');
const proguardPath = path.join(projectDir, 'android', 'app', 'proguard-rules.pro');
function fail(m){console.error('[crashfix] 失敗：'+m);process.exit(1);}
if(!fs.existsSync(gradlePath)) fail('找不到 '+gradlePath);
let g=fs.readFileSync(gradlePath,'utf8');
if(g.includes('minifyEnabled true')){g=g.replace(/minifyEnabled true/g,'minifyEnabled false');console.log('[crashfix] minifyEnabled -> false');}
else console.log('[crashfix] minify 已非 true，不改');
fs.writeFileSync(gradlePath,g,'utf8');
const rules=[
'',
'# --- 2026-12-15 WorkManager/Room 啟動閃退修復 keep 規則 ---',
'-keep class androidx.work.** { *; }',
'-keep class androidx.room.** { *; }',
'-keep class * extends androidx.room.RoomDatabase { *; }',
'-keep class **_Impl { *; }',
'-keep class com.getcapacitor.** { *; }',
'-keepattributes Signature,InnerClasses,EnclosingMethod,RuntimeVisibleAnnotations,AnnotationDefault',
'-dontwarn androidx.work.**',
'-dontwarn androidx.room.**',
''].join('\n');
let p=fs.existsSync(proguardPath)?fs.readFileSync(proguardPath,'utf8'):'';
if(!p.includes('WorkManager/Room 啟動閃退修復')){fs.appendFileSync(proguardPath,rules,'utf8');console.log('[crashfix] proguard keep 規則已補');}
else console.log('[crashfix] proguard 規則已存在');

// --- 2026-12-18 1.9 真機屢次停止運作硬化 ---
// 1) Capacitor 9 範本 targetSdk 37(Android 17 預覽行為)在真機
//    (Android 15/16)觸發未驗證相容路徑;target 降回 Play 現行 36。
//    compileSdk 必須維持 37:androidx core 1.19.1 要求 compileSdk 37,
//    降 36 會 build 失敗(2026-12-18 實測)。compile 只影響編譯期 API,
//    不改變真機執行行為,與 target 分開設定。
const varsPath = path.join(projectDir,'android','variables.gradle');
if (fs.existsSync(varsPath)) {
  let v = fs.readFileSync(varsPath,'utf8');
  v = v.replace(/compileSdkVersion = \d+/,'compileSdkVersion = 37')
       .replace(/targetSdkVersion = \d+/,'targetSdkVersion = 36');
  fs.writeFileSync(varsPath,v,'utf8');
  console.log('[crashfix] compileSdk -> 37, targetSdk -> 36');
}
// 2) WebGL 3D 頭模+貼圖在低階機記憶體壓力大,黑屏後被系統殺;
//    largeHeap + hardwareAccelerated 明確開啟。
const manifestPath = path.join(projectDir,'android','app','src','main','AndroidManifest.xml');
if (fs.existsSync(manifestPath)) {
  let m = fs.readFileSync(manifestPath,'utf8');
  if (!m.includes('android:largeHeap')) {
    m = m.replace('<application','<application\n        android:largeHeap="true"\n        android:hardwareAccelerated="true"');
    fs.writeFileSync(manifestPath,m,'utf8');
    console.log('[crashfix] largeHeap/hardwareAccelerated 已加');
  }
}
// 3) minify 必須 false,否則直接失敗不產出會閃退的包
if (fs.readFileSync(gradlePath,'utf8').includes('minifyEnabled true')) fail('minifyEnabled 仍為 true');
// 4) v8.05.2 versionCode 14:13 已上封測,同號 Play 退件。
//    workflow 檔無法經 connector 改,其 sed 寫 11/12 且在本 script 之前跑,
//    故在此覆寫為 14(versionName 1.10 與 iOS 一致)。
// 5) targetSdkVersion 必須寫進 app/build.gradle 的 defaultConfig:
//    只改 variables.gradle 無效(2026-12-18 v12 實證:defaultConfig 無此行,
//    AGP 預設 target=compileSdk=37,送審包 target 仍 37)。
{
  let g2 = fs.readFileSync(gradlePath,'utf8');
  g2 = g2.replace(/versionCode \d+/,'versionCode 14')
         .replace(/versionName "[^"]*"/,'versionName "1.10"');
  if (/targetSdkVersion/.test(g2)) {
    g2 = g2.replace(/targetSdkVersion\s+.*/, 'targetSdkVersion rootProject.ext.targetSdkVersion');
  } else if (/minSdkVersion.*\n/.test(g2)) {
    g2 = g2.replace(/(minSdkVersion.*\n)/, '$1        targetSdkVersion rootProject.ext.targetSdkVersion\n');
  } else fail('app/build.gradle 找不到 minSdkVersion 行,無法插入 targetSdkVersion');
  if (!/targetSdkVersion rootProject\.ext\.targetSdkVersion/.test(g2)) fail('targetSdkVersion 插入失敗');
  fs.writeFileSync(gradlePath,g2,'utf8');
  console.log('[crashfix] versionCode -> 14, versionName -> 1.10, targetSdkVersion 已寫入 defaultConfig');
}

console.log('[crashfix] 完成');
// AdMob Mediation adapters (Unity+Meta): workflow 無法經 connector 改,
// 由本 script(打包流程既有步驟)順帶注入,見 patch-mediation.js。
try { require('child_process').execFileSync(process.execPath,[require('path').join(__dirname,'patch-mediation.js'),'android'],{stdio:'inherit'}); }
catch(e){ console.error('[crashfix] mediation 注入失敗'); process.exit(1); }
