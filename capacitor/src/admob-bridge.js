/* ============================================================================
   遊戲舒壓 — AdMob 接線（App 版專用）
   ----------------------------------------------------------------------------
   由 scripts/prepare-www.js 在打包時注入 App 版的 index.html（網頁版的
   index.html 沒有這段，網頁版繼續用 AdSense）。

   現況：AdMob 帳號還沒申請，這裡全部是佔位符 ID。
   - 佔位符 ID 時，本檔案只做「偵測 + 記錄」，不會初始化 AdMob，
     遊戲會走原本的原生 fallback（提示「獎勵廣告將於 App 版接通 AdMob 後開放」），
     絕對不會發放假獎勵。
   - 拿到真的 AdMob App ID 與廣告版位 ID 後，把下面 CONFIG 換成真值，
     重新編譯即可啟用橫幅 + 獎勵廣告，不用改遊戲本體。
   ========================================================================== */
(function () {
  'use strict';

  /* 佔位符：申請到真的 AdMob ID 後再換掉。絕對不要編造 ca-app-pub ID。 */
  var CONFIG = {
    appId: 'ca-app-pub-XXXXXXXXXXXXXXXX~YYYYYYYYYY', // AndroidManifest 的 APPLICATION_ID（同值）
    bannerAdId: 'ca-app-pub-XXXXXXXXXXXXXXXX/ZZZZZZZZZZ',
    interstitialAdId: 'ca-app-pub-XXXXXXXXXXXXXXXX/ZZZZZZZZZZ',
    rewardAdId: 'ca-app-pub-XXXXXXXXXXXXXXXX/ZZZZZZZZZZ'
  };

  function isPlaceholder(id) {
    return !id || /X{3,}|Y{3,}|Z{3,}/.test(id);
  }

  /* 對外狀態：給遊戲本體與除錯用 */
  var ShuyaAdMob = {
    config: CONFIG,
    ready: false, // AdMob 插件初始化完成且可用
    hasRealIds: !isPlaceholder(CONFIG.appId) && !isPlaceholder(CONFIG.rewardAdId)
  };
  window.ShuyaAdMob = ShuyaAdMob;

  /* 只在原生 App 環境執行；網頁版完全不動。 */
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

  function init() {
    if (!ShuyaAdMob.hasRealIds) {
      console.log('[ShuyaAdMob] 佔位符 ID，未初始化 AdMob（需先申請 AdMob 帳號與版位 ID）。');
      return; // 遊戲走原本的原生 fallback，不發放獎勵
    }
    loadPlugin().then(function (AdMob) {
      return AdMob.initialize().then(function () { return AdMob; });
    }).then(function (AdMob) {
      ShuyaAdMob.ready = true;
      ShuyaAdMob.AdMob = AdMob;
      console.log('[ShuyaAdMob] AdMob 已初始化');
      // 橫幅：底部自適應橫幅
      return AdMob.showBanner({
        adId: CONFIG.bannerAdId,
        adSize: 'ADAPTIVE_BANNER',
        position: 'BOTTOM_CENTER',
        margin: 0
      }).catch(function (e) { console.log('[ShuyaAdMob] 橫幅顯示失敗', e); });
    }).then(function () {
      // 預載一則獎勵廣告，點了才播
      var AdMob = ShuyaAdMob.AdMob;
      if (!AdMob) return;
      return AdMob.prepareRewardVideoAd({ adId: CONFIG.rewardAdId })
        .catch(function (e) { console.log('[ShuyaAdMob] 獎勵廣告預載失敗', e); });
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
      if (window.IS_NATIVE && ShuyaAdMob.ready && ShuyaAdMob.AdMob) {
        var AdMob = ShuyaAdMob.AdMob;
        AdMob.showRewardVideoAd().then(function (reward) {
          var gotReward = !!(reward && reward.amount > 0);
          // 播完再預載下一則
          AdMob.prepareRewardVideoAd({ adId: CONFIG.rewardAdId }).catch(function () {});
          if (gotReward) { cb(); }
          else if (onUnavailable) { onUnavailable(); }
        }).catch(function () {
          if (onUnavailable) onUnavailable();
        });
        return;
      }
      return orig(cb, onUnavailable);
    };
  }

  wrapShowRewardedAd();
  init();
})();
