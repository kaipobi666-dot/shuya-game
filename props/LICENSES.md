# props/ 周邊道具 — 來源與授權（2026-12-15 查核）

全部 **CC0 1.0 Universal**（公眾領域奉獻）：可商用、可修改、可再散布、免標註。
CC0 法律文字：https://creativecommons.org/publicdomain/zero/1.0/
注意：CC0 不涵蓋商標（本批模型皆無品牌字樣/logo，已實看渲染確認）。
Mint 模型為 AI 生成（Mint Modeler），授權由 Mint 以製作者身分授予，各模型頁明載
「Free under CC0 1.0: no account, no attribution, commercial use allowed」。

原始搜尋紀錄：`~/workspace/game-apps/model-all-search/`（assets/、licenses/、renders/ 渲染證據）。

## 檔案清單

| 檔案 | 道具 | bytes | triangles | 原生 bbox (x×y×z) | 來源 | 授權 |
|---|---|---:|---:|---|---|---|
| cotton-swabs.glb | 棉花棒束（整束綁束、雙頭棉球，單一融合網格不可拆單支） | 1,832,656 | 19,708 | 1.04×1.90×1.04 | https://mint.gg/free-3d-models/medical-cotton-swabs | CC0 1.0 |
| instrument-tray.glb | 不鏽鋼器械托盤＋紙襯＋鏡/探針/鑷子/棉捲（4 mesh 可拆） | 30,452 | 728 | 約 0.28×0.04×0.21（真實尺寸） | https://3dassets.dev/assets/dental-practice-and-surgery-instrument-tray-33b4d81c | CC0 1.0 |
| tissue-box.glb | 藍色抽取式衛生紙盒＋抽出紙巾（紙巾烘焙在網格、不可動畫抽取） | 1,158,268 | 19,690 | 1.93×1.24×0.93 | https://mint.gg/free-3d-models/tissue-box | CC0 1.0 |
| dental-teeth-model.glb | 牙科教學牙齒模型（上下顎＋金屬鉸鏈，擺桌面像模型道具） | 1,130,328 | 18,776 | 1.90×1.83×1.64 | https://mint.gg/free-3d-models/dental-teeth-model | CC0 1.0 |
| pink-bar-of-soap.glb | 粉紅圓角肥皂（無 logo） | 1,013,912 | 19,598 | 1.90×0.67×1.16 | https://mint.gg/free-3d-models/pink-bar-of-soap | CC0 1.0 |
| white-toothpaste-tube.glb | 白牙膏管＋藍條＋白蓋（無品牌字，蓋在上） | 1,391,140 | 19,556 | 0.72×1.89×0.46 | https://mint.gg/free-3d-models/white-toothpaste-tube | CC0 1.0 |

合計 6,556,756 bytes（6.25 MiB）、98,056 triangles。每檔皆 <2MB。

SHA-256：
- cotton-swabs.glb `7ba12ccc22be33869a1e72df577d8d8f601e2e8214a51170305b35a622cc134a`
- instrument-tray.glb `63e3396b7ccd5c5227a8464473b25acb2cf79e5797ac7518b16f16c8f6228036`
- tissue-box.glb `3e8324bd1b85b011ced1d3938175ed71793f418307fd3c8883aafbcd30183c31`
- dental-teeth-model.glb `0903cb7a953a5878400330f1d101d9842fd5013bbc5c88f0fe4a5232ac30d9fe`
- pink-bar-of-soap.glb `a6cff40eecfc870c79ad41ea10f2a118135b4ece54d071e2f363d3b9f07190ec`
- white-toothpaste-tube.glb `08cd60937d280dd2a54fa38fe738c88111b4f11fd6e971cf97a5d2d9d08164f4`

## 沒選的同類候選（留在 model-all-search，未複製）
- tray-bamboo（竹浴缸托盤）：1,785,468 B、19,858 tris，雙盤交疊造型怪；器械托盤只要 30KB 且更像美容/牙科場景，勝出。
- human-gums-and-teeth（上下齒列＋牙齦）：1,302,796 B、18,966 tris，適合牙結石玩法底座；當背景道具浮空牙齦不合理，教學模型較像桌面擺設且較小。
- tissue-toilet-paper（捲筒衛生紙）：1,261,272 B，衛生紙盒更貼擠粉刺場景。

## 整合注意
- Mint 模型原生尺寸任意（長軸約 1.9 單位）、原點在模型中心、單 mesh/1 材質/3 貼圖，進場景必須縮放（見下表）。
- instrument-tray.glb 用 `KHR_mesh_quantization`（extensionsRequired）；repo 內 GLTFLoader.js 已含該擴充支援。原生為真實米制小尺寸，root scale 要放大約 4.4 倍，不要跟 Mint 模型用同一縮放邏輯。
- 每件 Mint 道具約 19k tris 對背景道具偏重：不要 6 件同時載入顯示（合計 6.25MiB/98k tris）。建議懶載入、只顯示當下組合（見下），或之後減面/壓貼圖再上。
- 本批未改 index.html / sw.js；整合時記得 sw.js 預快取清單與版本號同步（若要離線可用）。

## 建議擺位（鼻尖約 (0,-0.25,2)，相機在 +Z 看向原點）
現行 index.html 相機為 z=7.05、FOV 30（非 z≈5）；直式畫面在 z≈1 平面可視半寬僅約 0.8 單位，
所以道具只能當「畫面下緣桌面前景、左右邊緣半裁切」，放太旁邊（|x|>1）或太後面（z<0）會完全看不見。
下表位置皆在鼻尖下方（頂端 y ≤ -0.74），不擋鼻頭操作區；z=0.9–1.55 在鼻尖（z=2）之後、臉部兩側之前。

| 檔案 | position (x,y,z) | scale | rotation (rad) | 縮放後尺寸約 | 備註 |
|---|---|---:|---|---|---|
| instrument-tray.glb | (-0.05,-1.66,1.30) | 4.4 | x:-0.10 | 1.23×0.18×0.92 | 下緣桌面主托盤，半裁切出畫面底 |
| cotton-swabs.glb | (-0.70,-1.22,1.20) | 0.40 | y:0.30, z:0.08 | 0.42×0.76×0.41 | 左下，頂端 y≈-0.84 |
| tissue-box.glb | (0.58,-1.42,1.10) | 0.40 | y:-0.35 | 0.77×0.50×0.37 | 右下，右緣半裁切 |
| pink-bar-of-soap.glb | (0.48,-1.56,1.55) | 0.28 | y:-0.40 | 0.53×0.19×0.32 | 托盤右前緣上 |
| white-toothpaste-tube.glb | (0.88,-1.12,0.95) | 0.40 | y:-0.20, z:-0.06 | 0.29×0.76×0.18 | 右緣直立；與 tissue-box 二選一，勿同放右側 |
| dental-teeth-model.glb | (-0.72,-1.28,0.90) | 0.36 | y:0.35 | 0.68×0.66×0.59 | 左下；與 cotton-swabs 二選一，勿同放左側 |

建議組合：鼻頭場景常駐 = 托盤＋棉花棒＋衛生紙盒（＋肥皂點綴）；牙齒/牙膏留給牙齒模式或選單/拉遠視角的浴室層架，
不要在鼻頭特寫全塞。若相機真的拉到 z≈5，可視範圍更小，道具要再往中心收（|x|≤0.55）或只留托盤＋一件。
