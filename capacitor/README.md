# 遊戲舒壓 — Android 打包（Capacitor）

把網頁版遊戲（單一 HTML，v2.4.1）包成 Android App，用 **Capacitor 9**。
本地只做專案設定與驗證，不裝 Android SDK；實際編譯在 **GitHub Actions 雲端**跑。

- Bundle ID：`org.eu.daizuo.shuya`（暫定；`daizuo.eu.org` 批下來後再確認一次）
- 遊戲本體：repo 根目錄的 `index.html`（GitHub Pages 正在用的同一份），打包時由
  `scripts/prepare-www.js` 複製進 `www/`，**不改 repo 的 index.html**
- 雲端編譯：`.github/workflows/android-build.yml`（在 repo 根目錄）

## 檔案說明

| 檔案 | 用途 |
|---|---|
| `capacitor.config.json` | Capacitor 設定（appId、appName、webDir） |
| `package.json` / `package-lock.json` | 依賴：Capacitor 9.1.1、@capacitor-community/admob 9.0.0 |
| `src/admob-bridge.js` | AdMob 接線：橫幅 + 獎勵廣告，攔截遊戲的 `showRewardedAd` |
| `src/store-bridge.js` | 商店訂閱／內購接線位置（目前未接通，不做假購買） |
| `scripts/prepare-www.js` | 複製遊戲 HTML + bridge 到 `www/`，注入 script 標籤 |
| `scripts/patch-android-manifest.js` | 在 AndroidManifest 加入 AdMob App ID（目前是佔位符） |
| `scripts/patch-android-release-signing.js` | 在 app/build.gradle 加入 release 簽名設定（需金鑰 secrets） |

`android/`、`www/`、`node_modules/` 是產生出來的，不進 repo（見 `.gitignore`）；
雲端編譯時由 workflow 重新產生。

## 本地驗證（不用 Android SDK）

```sh
npm ci
node scripts/prepare-www.js /path/to/最新版index.html   # 預設用 ../index.html（repo 根目錄）
npx cap add android        # 產生 android/（只需要 Node，不需 Java/SDK）
node scripts/patch-android-manifest.js
npx cap sync android
```

本地沒有 Java / Android SDK，所以**本地編不出 APK**；編譯交給 GitHub Actions。

## 雲端編譯

推到 `main`（動到 `capacitor/**`、`index.html` 或 workflow 本身）就會觸發，
或在 GitHub → Actions → Android build → Run workflow 手動觸發。

- 一定會跑：debug APK（`assembleDebug`），編完上傳為 artifact `shuya-debug-apk`
- 有金鑰 secrets 才跑：release AAB（`bundleRelease`），上傳為 `shuya-release-aab`
  - 不會上傳到 Play、不送審

## 還缺什麼（才能走到上架）

### 1. AdMob（廣告）— 目前全是佔位符
- AdMob 帳號（建議用跟 AdSense 同一個 Google 帳號 `torotyas@gmail.com`）
- 真的 **App ID**（`ca-app-pub-…~…`）：換掉 `src/admob-bridge.js` 的 `CONFIG.appId`
  與 `scripts/patch-android-manifest.js` 的 `PLACEHOLDER_APP_ID`
- 真的廣告版位 ID：橫幅、插頁、獎勵廣告各一個，換掉 `CONFIG` 裡的 `bannerAdId` /
  `interstitialAdId` / `rewardAdId`
- 換成真 ID 後重新推一次，雲端編譯出的 APK 就會真的顯示廣告；
  佔位符狀態下 App 可以正常玩，但廣告位置只會顯示「接通 AdMob 後開放」，不會發放假獎勵

### 2. Play 訂閱／內購 — 目前只有接線位置
- Google Play Console 帳號（使用者說已有，需確認是哪個 Google 帳號、是否有效）
- 在 Play Console 建立商品：`shuya_pro_monthly`（NT$90／月）、`shuya_pro_yearly`（NT$690／年）
- 接 RevenueCat（`@revenuecat/purchases-capacitor`）或 Play Billing，
  在 `src/store-bridge.js` 的 `purchasePro()` / `restorePurchases()` 實作真的購買流程

### 3. 簽名金鑰（release AAB 才需要）
- 用 `keytool -genkeypair` 產生 release keystore，妥善保存（遺失無法更新 App）
- 在 repo → Settings → Secrets 設定：
  `ANDROID_KEYSTORE_BASE64`（keystore 檔案的 base64）、
  `ANDROID_KEYSTORE_PASSWORD`、`ANDROID_KEY_ALIAS`、`ANDROID_KEY_PASSWORD`
- 有 secrets 後，workflow 的 release 步驟才會跑

### 4. 上架資料（送審前才需要）
- App 圖示 512×512、功能圖片 1024×500、手機截圖（至少 2 張，建議 1080×1920）
- 商店文案、隱私權政策公開連結（遊戲已有 `#privacy` 頁面，需獨立公開網址）
- 年齡分級問卷、目標 API 等級確認（目前 compileSdk 37、targetSdk 37、minSdk 26）

## 注意事項

- 不要把真的 `ca-app-pub` ID、keystore 或密碼寫進 repo；ID 用上面的佔位符流程換，
  密碼一律走 GitHub Secrets。
- `daizuo.eu.org` 還在等審核，Bundle ID 是暫定；網域批下來後再確認要不要改
  （Bundle ID 一旦送審就不能改）。
