#!/usr/bin/env node
/* AdMob Mediation adapters: Unity Ads + Meta Audience Network (2026-12-18)
   用法: node scripts/patch-mediation.js android|ios
   背景: android/ 由 CI `cap add android` 重建、ios CapApp-SPM/Package.swift
   由 `cap sync ios` 重建(檔案標 DO NOT MODIFY),所以 adapter 依賴不能手改
   原生專案,必須在打包流程用本 script 冪等注入。

   帳號對照(填在 AdMob 後台 Mediation 群組的 mapping,不寫進程式碼):
   - Unity Game ID: Android 800541235 / iOS 800541240
     placements: BP_Banner_/BP_Interstitial_/BP_Rewarded_ + Android|iOS
   - Meta placements(Android): banner 1136140255881305_1136143399214324
     interstitial 1136140255881305_1136143542547643
     rewarded     1136140255881305_1136143699214294
     (iOS Meta placement 尚未建立,App Store 上架後補)
   - AppLovin MAX: 不接受新 publisher,未整合。

   版本依據 Google 官方 mediation 文件(2026-12-18 查):
   - Android Next-Gen: unity-ads 4.22.0 + mediation:unity 4.22.0.0
     + mediation:facebook 6.22.1.0,並 exclude legacy play-services-ads(-lite)
   - @capacitor-community/admob 9.0.0 預設 Next-Gen 1.2.1,adapter 以
     Next-Gen 1.7.0 驗證,故 variables.gradle 覆寫 mobileAdsNextGenVersion。
   - iOS SPM: googleads-mobile-ios-mediation-unity / -meta (branch main),
     products UnityAdapterTarget / MetaAdapterTarget。 */
const fs = require('fs');
const path = require('path');
const projectDir = path.resolve(__dirname, '..');
const mode = process.argv[2];
function fail(m){console.error('[mediation] 失敗:'+m);process.exit(1);}

if (mode === 'android') {
  const gradlePath = path.join(projectDir,'android','app','build.gradle');
  const varsPath = path.join(projectDir,'android','variables.gradle');
  const proguardPath = path.join(projectDir,'android','app','proguard-rules.pro');
  if (!fs.existsSync(gradlePath)) fail('找不到 '+gradlePath+'(先 cap add android)');
  let g = fs.readFileSync(gradlePath,'utf8');
  if (!g.includes('com.google.ads.mediation:unity')) {
    g += [
      '',
      '// --- AdMob Mediation: Unity + Meta (patch-mediation.js) ---',
      'dependencies {',
      "    implementation 'com.unity3d.ads:unity-ads:4.22.0'",
      "    implementation 'com.google.ads.mediation:unity:4.22.0.0'",
      "    implementation 'com.google.ads.mediation:facebook:6.22.1.0'",
      '}',
      'configurations.configureEach {',
      "    exclude group: 'com.google.android.gms', module: 'play-services-ads'",
      "    exclude group: 'com.google.android.gms', module: 'play-services-ads-lite'",
      '}',
      ''
    ].join('\n');
    fs.writeFileSync(gradlePath,g,'utf8');
    console.log('[mediation] Android adapter 依賴已注入');
  } else console.log('[mediation] Android adapter 已存在');
  if (fs.existsSync(varsPath)) {
    let v = fs.readFileSync(varsPath,'utf8');
    if (!v.includes('mobileAdsNextGenVersion')) {
      v = v.replace(/ext\s*\{/, "ext {\n    mobileAdsNextGenVersion = '1.7.0'");
      fs.writeFileSync(varsPath,v,'utf8');
      console.log('[mediation] Next-Gen SDK 覆寫 1.7.0');
    }
  }
  let p = fs.existsSync(proguardPath) ? fs.readFileSync(proguardPath,'utf8') : '';
  if (!p.includes('mediation adapter keep')) {
    fs.appendFileSync(proguardPath, [
      '',
      '# --- mediation adapter keep (patch-mediation.js) ---',
      '-keep class com.google.ads.mediation.** { *; }',
      '-keep class com.facebook.ads.** { *; }',
      '-keep class com.unity3d.ads.** { *; }',
      '-keep class com.unity3d.services.** { *; }',
      ''
    ].join('\n'),'utf8');
    console.log('[mediation] proguard keep 已補');
  }
} else if (mode === 'ios') {
  const pkgPath = path.join(projectDir,'ios','App','CapApp-SPM','Package.swift');
  if (!fs.existsSync(pkgPath)) fail('找不到 '+pkgPath+'(先 cap sync ios)');
  let s = fs.readFileSync(pkgPath,'utf8');
  if (s.includes('googleads-mobile-ios-mediation-unity')) {
    console.log('[mediation] iOS adapter 已存在');
  } else {
    // 在 dependencies 陣列尾端(最後一個 .package 行後)加兩個 SPM 套件
    s = s.replace(/(\.package\(name: "CapacitorPluginCdvPurchase"[^\n]*)(\n\s*\]\s*,\s*\n\s*targets:)/,
      '$1,\n        .package(url: "https://github.com/googleads/googleads-mobile-ios-mediation-unity.git", branch: "main"),\n' +
      '        .package(url: "https://github.com/googleads/googleads-mobile-ios-mediation-meta.git", branch: "main")\n$2');
    s = s.replace(/(\.product\(name: "CapacitorPluginCdvPurchase"[^\n]*)(\n\s*\]\s*\n\s*\)\s*\n\s*\]\s*\n\))/,
      '$1,\n                .product(name: "UnityAdapterTarget", package: "googleads-mobile-ios-mediation-unity"),\n' +
      '                .product(name: "MetaAdapterTarget", package: "googleads-mobile-ios-mediation-meta")\n$2');
    if (!s.includes('UnityAdapterTarget') || !s.includes('MetaAdapterTarget'))
      fail('Package.swift 結構與預期不符,未注入(檢查 cap sync 產出格式)');
    fs.writeFileSync(pkgPath,s,'utf8');
    console.log('[mediation] iOS SPM adapter 已注入');
  }
} else fail('用法: node scripts/patch-mediation.js android|ios');
console.log('[mediation] 完成 '+mode);
