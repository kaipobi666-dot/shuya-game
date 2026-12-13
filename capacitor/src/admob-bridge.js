/* ============================================================================
   啵啵舒壓館 — AdMob 接線（App 版專用）
   ----------------------------------------------------------------------------
   由 scripts/prepare-www.js 在打包時注入 App 版的 index.html（網頁版的
   index.html 沒有這段，網頁版繼續用 AdSense）。

   現況：AdMob 已開通，Android / iOS 各有自己的 App ID 與三個廣告單元
   （橫幅 / 全螢幕插頁 / 獎勵），依平台自動選用，全部是真值：
   - Android App ID 在 AndroidManifest 的 APPLICATION_ID
     （scripts/patch-android-manifest.js 打包時寫入）。
   - iOS App ID 在 ios/App/App/Info.plist 的 GADApplicationIdentifier。
   本檔案只負責廣告單元 ID 與呼叫流程，App ID 不在這裡生效（僅供對照）。

   初始化順序（皆在 initialize 之前，任一步失敗都不擋遊戲）：
   1. UMP 同意流程：requestConsentInfo → 需要時 showConsentForm
      （EEA / UK / 瑞士 / 美國州法規要求；canRequestAds 為 false 時不載廣告）。
   2. iOS ATT：requestTrackingAuthorization（Info.plist 已有
      NSUserTrackingUsageDescription；Android 呼叫為 no-op）。
   3. AdMob.initialize → 橫幅 + 預載插頁 + 預載獎勵。

   對外介面：
   - window.showInterstitialIfReady()：結算時呼叫；就緒才播、播完自動重載，
     未就緒靜默跳過（回傳 false），永遠不會 throw。
   - window.showRewardedAd(cb, onUnavailable)：攔截遊戲原本的函式，
     AdMob 就緒時播真實獎勵廣告，拿到獎勵才呼叫 cb()；
     未就緒交回遊戲原本的原生 fallback，絕不發放假獎勵。
   - window.ShuyaAdMob：狀態 / 設定（除錯用），含 showPrivacyOptionsForm()
     供日後設定頁放「隱私選項」入口（UMP 要求 EEA 用戶能更改同意）。
   ========================================================================== */
(function () {
  'use strict';

  /* 廣告單元依平台分開：Android 與 iOS 的單元不能混用（混用不會填充）。 */
  var AD_UNITS = {
    android: {
      appId: 'ca-app-pub-6187255672771396~9372570789', // AndroidManifest APPLICATION_ID（同值）
      bannerAdId: 'ca-app-pub-6187255672771396/6746407443',
      interstitialAdId: 'ca-app-pub-6187255672771396/7903255641',
      rewardAdId: 'ca-app-pub-6187255672771396/2799423574'
    },
    ios: {
      appId: 'ca-app-pub-6187255672771396~1032714634', // Info.plist GADApplicationIdentifier（同值）
      bannerAdId: 'ca-app-pub-6187255672771396/6253251721',
      interstitialAdId: 'ca-app-pub-6187255672771396/4261513204',
      rewardAdId: 'ca-app-pub-6187255672771396/4940170054'
    }
  };

  function detectPlatform() {
    try {
      if (window.Capacitor && typeof window.Capacitor.getPlatform === 'function') {
        return window.Capacitor.getPlatform(); // 'ios' | 'android' | 'web'
      }
    } catch (e) { /* 落到 UA 判斷 */ }
    return /iPhone|iPad|iPod/i.test(navigator.userAgent || '') ? 'ios' : 'android';
  }

  var platform = detectPlatform();
  var CONFIG = AD_UNITS[platform] || AD_UNITS.android;

  /* v5.53 測試廣告模式（ad-bridge-fix patch 1）：開啟時改用 Google 官方 demo 單元
     （不綁帳號、不計報表、不會 invalid traffic），在 app 未過 AdMob 審查前驗證
     bridge→SDK→顯示全鏈路。開啟：localStorage.setItem('shuyaTestAds','1') 後重開 App，
     或把 TEST_ADS_DEFAULT 改 true 打內部測試版。正式上架版必須關閉（預設 false）。 */
  var TEST_ADS_DEFAULT = false;
  var testAds = TEST_ADS_DEFAULT;
  try { testAds = testAds || localStorage.getItem('shuyaTestAds') === '1'; } catch (e) {}
  if (testAds) {
    var DEMO_UNITS = {
      android: { bannerAdId: 'ca-app-pub-3940256099942544/9214589741',
                 interstitialAdId: 'ca-app-pub-3940256099942544/1033173712',
                 rewardAdId: 'ca-app-pub-3940256099942544/5224354917' },
      ios:     { bannerAdId: 'ca-app-pub-3940256099942544/2435281174',
                 interstitialAdId: 'ca-app-pub-3940256099942544/4411468910',
                 rewardAdId: 'ca-app-pub-3940256099942544/1712485313' }
    };
    var demo = DEMO_UNITS[platform] || DEMO_UNITS.android;
    CONFIG = { appId: CONFIG.appId, bannerAdId: demo.bannerAdId,
               interstitialAdId: demo.interstitialAdId, rewardAdId: demo.rewardAdId };
  }

  /* 對外狀態：給遊戲本體與除錯用 */
  var ShuyaAdMob = {
    platform: platform,
    testAds: testAds,
    config: CONFIG,
    ready: false, // AdMob 插件初始化完成且可用
    canRequestAds: null, // UMP 結果；null = 尚未跑完
    consentStatus: null,
    interstitialReady: false,
    bannerMargin: null, // 實際送出的 margin（dp/pt），除錯用
    noAds: false, // 已買永久去廣告：停橫幅/插頁，獎勵廣告保留自願看
    AdMob: null
  };
  try { ShuyaAdMob.noAds = localStorage.getItem('noAdsOwned') === '1'; } catch (e) { /* 忽略 */ }
  /* 購買/恢復永久去廣告後由遊戲本體呼叫：立刻收橫幅、停插頁。 */
  ShuyaAdMob.setNoAds = function (v) {
    ShuyaAdMob.noAds = !!v;
    if (ShuyaAdMob.noAds) {
      ShuyaAdMob.interstitialReady = false;
      setBannerSpacerHeight(0);
      if (ShuyaAdMob.AdMob && typeof ShuyaAdMob.AdMob.hideBanner === 'function') {
        ShuyaAdMob.AdMob.hideBanner().catch(function () {});
      }
    }
  };
  window.ShuyaAdMob = ShuyaAdMob;

  /* 插頁對外函式先掛好（初始化完成前 / 網頁版呼叫都安全，靜默跳過）。
     真正的實作在 init 成功後換上。 */
  window.showInterstitialIfReady = function () { return false; };

  /* 只在原生 App 環境執行；網頁版完全不動（上面的 stub 保留）。 */
  if (!window.IS_NATIVE) return;

  /* 動態載入 AdMob 插件 JS（prepare-www.js 已把它複製成 www/admob-plugin.js）。
     插件本身會在 window.Capacitor.Plugins 註冊 AdMob。 */
  function loadPlugin() {
    return new Promise(function (resolve, reject) {
      if (window.Capacitor && window.Capacitor.Plugins && window.Capacitor.Plugins.AdMob) {
        resolve(window.Capacitor.Plugins.AdMob);
        return;
      }
      var s = document.createElement('script');
      s.src = 'admob-plugin.js';
      s.onload = function () {
        var AdMob = window.Capacitor && window.Capacitor.Plugins && window.Capacitor.Plugins.AdMob;
        if (AdMob) resolve(AdMob);
        else reject(new Error('AdMob plugin not registered'));
      };
      s.onerror = function () { reject(new Error('admob-plugin.js 載入失敗')); };
      document.head.appendChild(s);
    });
  }

  /* ---- UMP 同意流程 -------------------------------------------------------
     requestConsentInfo 依用戶地區判斷是否需要同意表單；需要且表單可用時
     showConsentForm。回傳 canRequestAds；任何錯誤都回 true（不擋遊戲、
     不因同意流程故障而完全沒廣告），但明確 canRequestAds=false 時尊重它。 */
  function runConsentFlow(AdMob) {
    if (typeof AdMob.requestConsentInfo !== 'function') return Promise.resolve(true);
    return AdMob.requestConsentInfo({ tagForUnderAgeOfConsent: false })
      .then(function (info) {
        if (info && info.isConsentFormAvailable && info.status === 'REQUIRED'
            && typeof AdMob.showConsentForm === 'function') {
          return AdMob.showConsentForm();
        }
        return info;
      })
      .then(function (info) {
        ShuyaAdMob.consentStatus = info ? info.status : null;
        ShuyaAdMob.privacyOptionsRequirementStatus =
          info ? info.privacyOptionsRequirementStatus : null;
        ShuyaAdMob.canRequestAds = !info || info.canRequestAds !== false;
        console.log('[ShuyaAdMob] UMP 同意狀態', ShuyaAdMob.consentStatus,
          'canRequestAds=' + ShuyaAdMob.canRequestAds);
        return ShuyaAdMob.canRequestAds;
      })
      .catch(function (e) {
        console.log('[ShuyaAdMob] UMP 同意流程失敗，繼續初始化', e);
        ShuyaAdMob.canRequestAds = true;
        return true;
      });
  }

  /* ---- iOS ATT ------------------------------------------------------------
     只在 iOS 且狀態為 notDetermined 時跳系統授權框；已決定過就不再問。
     插件的 requestTrackingAuthorization 在 Android / 舊 iOS 為 no-op。 */
  function runTrackingAuthorization(AdMob) {
    if (platform !== 'ios' || typeof AdMob.requestTrackingAuthorization !== 'function') {
      return Promise.resolve();
    }
    var statusCheck = (typeof AdMob.trackingAuthorizationStatus === 'function')
      ? AdMob.trackingAuthorizationStatus().catch(function () { return null; })
      : Promise.resolve(null);
    return statusCheck.then(function (res) {
      var status = res && res.status;
      ShuyaAdMob.trackingAuthorizationStatus = status || null;
      if (status && status !== 'notDetermined') return null;
      return AdMob.requestTrackingAuthorization();
    }).catch(function (e) {
      console.log('[ShuyaAdMob] ATT 授權請求失敗，繼續初始化', e);
    });
  }

  /* ---- 橫幅版面 -----------------------------------------------------------
     底部結構（index.html .bottom-stack）：工具 dock → cat-nav 導覽列 →
     （網頁版 AdSense bottom-ad，原生版高度 0）。
     原生橫幅錨在螢幕底部，會蓋住最底下的 cat-nav，所以 margin 留出
     cat-nav 的高度，讓橫幅坐在導覽列正上方、不重疊不誤點。
     單位：插件 margin 是 dp（Android）/ points（iOS），與 CSS px 等值，
     不需換算；且兩平台原生端都已把 margin 疊在 safe-area 之上
     （iOS 錨 safeAreaLayoutGuide、Android 另加 bottom inset），
     所以這裡只給導覽列高度、不要再加 safe-area，否則會多留一截空白。
     另外在 cat-nav 上方插入等高 spacer（高度跟 bannerAdSizeChanged），
     把工具 dock 往上推，橫幅才不會蓋住 dock。
     （不要改用 index.html 的 --bottom-padding：那會把整個 stack 連同
     cat-nav 一起往上推，導覽列反而會被橫幅蓋住。） */
  var FALLBACK_NAV_HEIGHT = 68; // cat-nav 實測約 68px（按鈕 46 + 內距邊框 14 + 底部留白 8）
  var bannerSpacer = null;

  function measureNavHeight() {
    var nav = document.querySelector('.cat-nav');
    if (nav) {
      var h = nav.getBoundingClientRect().height;
      if (h > 0) return Math.round(h);
    }
    return FALLBACK_NAV_HEIGHT;
  }

  function ensureBannerSpacer() {
    if (bannerSpacer) return bannerSpacer;
    var stack = document.querySelector('.bottom-stack');
    var nav = stack && stack.querySelector('.cat-nav');
    if (!stack || !nav) return null;
    bannerSpacer = document.createElement('div');
    bannerSpacer.className = 'admob-banner-spacer';
    bannerSpacer.setAttribute('aria-hidden', 'true');
    bannerSpacer.style.cssText =
      'height:0;flex:none;pointer-events:none;transition:height .2s ease';
    stack.insertBefore(bannerSpacer, nav);
    return bannerSpacer;
  }

  function setBannerSpacerHeight(px) {
    var spacer = ensureBannerSpacer();
    if (spacer) spacer.style.height = Math.max(0, Math.round(px || 0)) + 'px';
  }

  function showBanner(AdMob) {
    if (ShuyaAdMob.noAds) return Promise.resolve(); // 已買永久去廣告
    var margin = measureNavHeight();
    ShuyaAdMob.bannerMargin = margin;
    ensureBannerSpacer();
    if (typeof AdMob.addListener === 'function') {
      AdMob.addListener('bannerAdSizeChanged', function (size) {
        if (size && size.height > 0) setBannerSpacerHeight(size.height);
      }).catch(function () {});
      AdMob.addListener('bannerAdFailedToLoad', function () {
        setBannerSpacerHeight(0);
      }).catch(function () {});
    }
    return AdMob.showBanner({
      adId: CONFIG.bannerAdId,
      isTesting: testAds,
      adSize: 'ADAPTIVE_BANNER',
      position: 'BOTTOM_CENTER',
      margin: margin
    }).catch(function (e) {
      console.log('[ShuyaAdMob] 橫幅顯示失敗', e);
      setBannerSpacerHeight(0);
    });
  }

  /* ---- 插頁廣告：預載 / 播完重載 / 未就緒靜默跳過 ------------------------ */
  var interstitialLoading = false;

  function prepareInterstitial(AdMob) {
    if (ShuyaAdMob.noAds) return Promise.resolve(); // 已買永久去廣告
    if (interstitialLoading || ShuyaAdMob.interstitialReady) return Promise.resolve();
    interstitialLoading = true;
    return AdMob.prepareInterstitial({ adId: CONFIG.interstitialAdId, isTesting: testAds })
      .then(function () { ShuyaAdMob.interstitialReady = true; })
      .catch(function (e) {
        ShuyaAdMob.interstitialReady = false;
        console.log('[ShuyaAdMob] 插頁廣告預載失敗', e);
      })
      .then(function () { interstitialLoading = false; });
  }

  function installInterstitial(AdMob) {
    if (typeof AdMob.addListener === 'function') {
      AdMob.addListener('interstitialAdDismissed', function () {
        ShuyaAdMob.interstitialReady = false;
        prepareInterstitial(AdMob);
      }).catch(function () {});
      AdMob.addListener('interstitialAdFailedToShow', function () {
        ShuyaAdMob.interstitialReady = false;
        prepareInterstitial(AdMob);
      }).catch(function () {});
    }
    window.showInterstitialIfReady = function () {
      if (ShuyaAdMob.noAds) return false; // 已買永久去廣告
      if (!ShuyaAdMob.ready || !ShuyaAdMob.interstitialReady) {
        prepareInterstitial(AdMob); // 順手補預載，下次結算就有得播
        return false;
      }
      ShuyaAdMob.interstitialReady = false;
      AdMob.showInterstitial()
        .then(function () { prepareInterstitial(AdMob); })
        .catch(function (e) {
          console.log('[ShuyaAdMob] 插頁廣告顯示失敗', e);
          prepareInterstitial(AdMob);
        });
      return true;
    };
  }

  /* ---- 獎勵廣告：預載 / 播完重載 ----------------------------------------- */
  var rewardLoading = false;

  function prepareReward(AdMob) {
    if (rewardLoading) return Promise.resolve();
    rewardLoading = true;
    return AdMob.prepareRewardVideoAd({ adId: CONFIG.rewardAdId, isTesting: testAds })
      .catch(function (e) { console.log('[ShuyaAdMob] 獎勵廣告預載失敗', e); })
      .then(function () { rewardLoading = false; });
  }

  function init() {
    loadPlugin().then(function (AdMob) {
      ShuyaAdMob.AdMob = AdMob;
      /* UMP 先、ATT 後（避免兩個系統框疊在一起），兩者都在 initialize 前。 */
      return runConsentFlow(AdMob)
        .then(function (canRequestAds) {
          if (!canRequestAds) {
            console.log('[ShuyaAdMob] UMP canRequestAds=false，本次不載入廣告');
            return null;
          }
          return runTrackingAuthorization(AdMob)
            .then(function () { return AdMob.initialize(); })
            .then(function () { return AdMob; });
        });
    }).then(function (AdMob) {
      if (!AdMob) return null;
      ShuyaAdMob.ready = true;
      console.log('[ShuyaAdMob] AdMob 已初始化（' + platform + '）');
      installInterstitial(AdMob);
      ShuyaAdMob.showPrivacyOptionsForm = function () {
        if (typeof AdMob.showPrivacyOptionsForm === 'function') {
          return AdMob.showPrivacyOptionsForm();
        }
        return Promise.resolve();
      };
      return showBanner(AdMob).then(function () {
        return Promise.all([prepareInterstitial(AdMob), prepareReward(AdMob)]);
      });
    }).catch(function (e) {
      console.log('[ShuyaAdMob] AdMob 初始化失敗', e);
      ShuyaAdMob.ready = false;
    });
  }

  /* 攔截遊戲的 showRewardedAd：AdMob 就緒時播真實獎勵廣告，
     拿到獎勵才呼叫 cb()；否則交回遊戲原本的流程（原生 fallback 提示）。 */
  function wrapShowRewardedAd() {
    if (typeof window.showRewardedAd !== 'function') return;
    var orig = window.showRewardedAd;
    window.showRewardedAd = function (cb, onUnavailable) {
      if (typeof window.__adCapGate === 'function' && !window.__adCapGate()) { if (onUnavailable) onUnavailable(); return; }
      var _cb = cb; cb = function () { if (typeof window.__adRewardDone === 'function') window.__adRewardDone(); if (_cb) _cb(); };
      if (!window.IS_NATIVE) return orig(cb, onUnavailable);
      /* v5.9：原生版一律攔截。未就緒/未預載時先嘗試載入再播，
         失敗給明確提示，不再按了沒反應（新 App 無填充時也會告知）。 */
      var toast = (typeof window.showToast === 'function') ? window.showToast : function () {};
      if (!ShuyaAdMob.ready || !ShuyaAdMob.AdMob) {
        toast('廣告載入中，請稍後再試一次');
        if (onUnavailable) onUnavailable();
        return;
      }
      var AdMob = ShuyaAdMob.AdMob;
      toast('廣告載入中…');
      prepareReward(AdMob).then(function () {
        return AdMob.showRewardVideoAd();
      }).then(function (reward) {
        var gotReward = !!(reward && reward.amount > 0);
        prepareReward(AdMob);
        if (gotReward) { cb(); }
        else { toast('廣告還沒準備好，請稍後再試'); if (onUnavailable) onUnavailable(); }
      }).catch(function (e) {
        console.log('[ShuyaAdMob] 獎勵廣告顯示失敗', e);
        prepareReward(AdMob);
        toast('目前沒有可播放的廣告，請稍後再試');
        if (onUnavailable) onUnavailable();
      });
    };
  }

  wrapShowRewardedAd();
  init();
})();
