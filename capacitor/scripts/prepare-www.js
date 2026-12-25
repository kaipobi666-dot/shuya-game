#!/usr/bin/env node
/* 準備 Capacitor 的 www/ 資產：
   1. 複製遊戲最新版 index.html（來源：repo 根目錄的 index.html，預設 ../index.html）
   2. 複製 AdMob 插件 JS、admob-bridge.js、store-bridge.js 到 www/
   3. 在 www/index.html 的 </body> 前注入兩個 bridge script 標籤
   用法：node scripts/prepare-www.js [來源 index.html 路徑]
   失敗時以非零結束（CI 會直接失敗，不會靜悄悄編出舊版）。 */
const fs = require('fs');
const path = require('path');

const projectDir = path.resolve(__dirname, '..');
const srcIndex = path.resolve(process.argv[2] || path.join(projectDir, '..', 'index.html'));
const wwwDir = path.join(projectDir, 'www');

function fail(msg) { console.error('[prepare-www] 失敗：' + msg); process.exit(1); }

if (!fs.existsSync(srcIndex)) fail('找不到遊戲 index.html：' + srcIndex);

const html = fs.readFileSync(srcIndex, 'utf8');
// 防呆：確認是 v2.4+ 的遊戲（有存檔與隱私頁），避免誤拿舊版或別的檔案
if (!html.includes('shuya_save_v1') || !html.includes('#privacy')) {
  fail('來源 index.html 不含 shuya_save_v1 / #privacy，看起來不是最新版遊戲，停止。');
}
if (!html.includes('</body>')) fail('來源 index.html 沒有 </body>，無法注入 bridge。');

// 清掉舊的 www/，避免殘留舊檔
fs.rmSync(wwwDir, { recursive: true, force: true });
fs.mkdirSync(wwwDir, { recursive: true });

const injected = html.replace(
  '</body>',
  '\n<!-- App 打包注入：AdMob / 商店接線（網頁版 index.html 沒有這段） -->\n'
  + '<script src="admob-bridge.js"></script>\n'
  + '<script src="purchase-marker.js"></script>\n'
  + '<script src="purchase-plugin.js"></script>\n'
  + '<script src="store-bridge.js"></script>\n</body>'
);
fs.writeFileSync(path.join(wwwDir, 'index.html'), injected, 'utf8');

// AdMob 插件 JS（UMD，會在 window.Capacitor.Plugins 註冊 AdMob）
const pluginJs = path.join(projectDir, 'node_modules', '@capacitor-community', 'admob', 'dist', 'plugin.js');
if (!fs.existsSync(pluginJs)) fail('找不到 AdMob 插件 JS：' + pluginJs);
const pluginCode = fs.readFileSync(pluginJs, 'utf8');
if (!pluginCode.includes("registerPlugin('AdMob'")) fail('AdMob 插件 JS 未包含 registerPlugin(\'AdMob\'），版本可能不符。');
fs.copyFileSync(pluginJs, path.join(wwwDir, 'admob-plugin.js'));

// 內購插件 JS：marker 設定 window.CdvPurchaseCapacitor，store.js 提供 CdvPurchase 全域
const purchaseDir = path.join(projectDir, 'node_modules', 'capacitor-plugin-cdv-purchase', 'www');
const purchaseMarker = path.join(purchaseDir, 'capacitor-plugin.js');
const purchasePlugin = path.join(purchaseDir, 'store.js');
if (!fs.existsSync(purchaseMarker) || !fs.existsSync(purchasePlugin)) {
  fail('找不到內購插件 JS：' + purchaseDir + '（先 npm install）');
}
if (!fs.readFileSync(purchasePlugin, 'utf8').includes('CdvPurchase')) {
  fail('內購插件 JS 未包含 CdvPurchase，版本可能不符。');
}
fs.copyFileSync(purchaseMarker, path.join(wwwDir, 'purchase-marker.js'));
fs.copyFileSync(purchasePlugin, path.join(wwwDir, 'purchase-plugin.js'));

for (const f of ['admob-bridge.js', 'store-bridge.js']) {
  const src = path.join(projectDir, 'src', f);
  if (!fs.existsSync(src)) fail('找不到 ' + src);
  fs.copyFileSync(src, path.join(wwwDir, f));
}

// v5.52 客戶語音包 voices/（120 mp3）必須跟著進 App，否則 iOS/Android 沒聲音
const voicesSrc = path.join(path.dirname(srcIndex), 'voices');
if (!fs.existsSync(voicesSrc)) fail('找不到客戶語音包 voices/：' + voicesSrc);
fs.cpSync(voicesSrc, path.join(wwwDir, 'voices'), { recursive: true });
const voiceCount = fs.readdirSync(path.join(wwwDir, 'voices')).filter(f => f.endsWith('.mp3')).length;
if (voiceCount < 120) fail('voices/ 語音檔不足 120：' + voiceCount);

// v5.57 Three.js 本機檔（3D 鼻頭粉刺）必須跟著進 App，離線可用
const threeSrc = path.join(path.dirname(srcIndex), 'three.min.js');
if (!fs.existsSync(threeSrc)) fail('找不到 three.min.js：' + threeSrc);
fs.copyFileSync(threeSrc, path.join(wwwDir, 'three.min.js'));
// 必備資產缺一不可：缺了直接失敗並指名，避免靜默跳過產出缺資產的包
// （2026-12-15 教訓：遠端 prepare-www 舊版未複製新雙頭，workflow Verify 的 ls 以 exit 2 失敗且看不出原因）
['GLTFLoader.js','head-uncle.glb','head-handsome.glb','roots-mpfb.json','skin-uncle-diffuse.jpg','skin-handsome-diffuse.jpg'].forEach(f=>{const s2=path.join(path.dirname(srcIndex),f);if(!fs.existsSync(s2))fail('必備資產缺失：'+f+'（repo 根目錄找不到，先上傳該檔再打包）');fs.copyFileSync(s2,path.join(wwwDir,f));});
['head-cc0.glb','skin-face-diffuse.jpg','skin-face-normal.jpg','skin-face-rough.jpg','skin-uncle-normal.jpg','skin-uncle-rough.jpg','skin-handsome-normal.jpg','skin-handsome-rough.jpg','skin-mouth.jpg','face.jpg','face-blink.jpg','face-pain.jpg','face2.jpg','face2-blink.jpg','face2-pain.jpg','ear-canal.jpg','teeth.jpg','nails-long.jpg','paste-tube.jpg','soap.jpg','cry1.mp3','cry2.mp3','cry3.mp3','icon-180.png','icon-192.png','manifest.json'].forEach(f=>{const s2=path.join(path.dirname(srcIndex),f);if(fs.existsSync(s2))fs.copyFileSync(s2,path.join(wwwDir,f));});
['props','sfx'].forEach(d=>{const s2=path.join(path.dirname(srcIndex),d);if(fs.existsSync(s2))fs.cpSync(s2,path.join(wwwDir,d),{recursive:true});});
// v8.05.2 assets/(12臉faces.bin/json/tex/台灣腔voice)必備:缺檔fail指名
const assetsSrc=path.join(path.dirname(srcIndex),'assets');
if(!fs.existsSync(assetsSrc))fail('必備資產缺失：assets/（repo 根目錄找不到）');
fs.cpSync(assetsSrc,path.join(wwwDir,'assets'),{recursive:true});
// 語音 mp3 二進位無法 snapshot push，repo 以 .mp3.b64 存；缺 mp3 時由 b64 還原進 www（build #68 根源修復）
['classic-clear','classic-switch','classic-tutorial','gnm-clear','gnm-switch','gnm-tutorial'].forEach(function(n){var rel='assets/voice/'+n+'.mp3';var dst=path.join(wwwDir,rel);var b64=path.join(path.dirname(srcIndex),rel+'.b64');if((!fs.existsSync(dst)||!fs.statSync(dst).size)&&fs.existsSync(b64)){fs.mkdirSync(path.dirname(dst),{recursive:true});fs.writeFileSync(dst,Buffer.from(fs.readFileSync(b64,'utf8').replace(/\s/g,''),'base64'));}if(!fs.existsSync(dst)||!fs.statSync(dst).size)fail('必備資產缺失：'+rel+'（mp3 與 .b64 皆無）');});
['assets/faces.json'].forEach(f=>{const s2=path.join(path.dirname(srcIndex),f);if(!fs.existsSync(s2)||!fs.statSync(s2).size)fail('必備資產缺失：'+f);});
// 遠端 repo 以 .b64 分片存 faces.bin/tex（index 有 fallback 解碼）；本機 raw 亦可，二擇一必備
[['assets/faces.bin','assets/faces.bin.0.b64'],['assets/tex-uncle.jpg','assets/tex-uncle.jpg.b64'],['assets/tex-young.jpg','assets/tex-young.jpg.b64'],['assets/tex-mid.jpg','assets/tex-mid.jpg.b64'],['assets/tex-strawberry.jpg','assets/tex-strawberry.jpg.b64']].forEach(function(pair){var ok=pair.some(function(f){var s2=path.join(path.dirname(srcIndex),f);return fs.existsSync(s2)&&fs.statSync(s2).size>0;});if(!ok)fail('必備資產缺失：'+pair.join(' 或 '));});
// v8.05.2 新版頁面與圖示必備
['about.html','contact.html','privacy.html','terms.html','icon-512.png','sw.js'].forEach(f=>{const s2=path.join(path.dirname(srcIndex),f);if(!fs.existsSync(s2))fail('必備資產缺失：'+f);fs.copyFileSync(s2,path.join(wwwDir,f));});
const out = fs.statSync(path.join(wwwDir, 'index.html'));
console.log('[prepare-www] 完成：www/index.html ' + out.size + ' bytes（來源 ' + srcIndex + '）');
console.log('[prepare-www] 已複製 admob-plugin.js / purchase-marker.js / purchase-plugin.js / admob-bridge.js / store-bridge.js，已注入 bridge script。');
