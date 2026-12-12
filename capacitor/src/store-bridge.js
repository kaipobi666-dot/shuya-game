/* ============================================================================
   啵啵舒壓館 — 內購接線（App 版專用）：永久去廣告買斷＋賺錢包（v5.10 雙貨幣：真錢買的叫賺錢，遊戲賺的叫金幣），無訂閱
   ----------------------------------------------------------------------------
   由 scripts/prepare-www.js 在打包時注入 App 版 index.html（網頁版沒有這段，
   網頁版點購買只提示「請在 App 內購買」）。

   插件：capacitor-plugin-cdv-purchase（CdvPurchase），原生走 StoreKit 2 /
   Google Play Billing，不需第三方帳號。prepare-www.js 會把插件的
   www/capacitor-plugin.js（marker）與 www/store.js 複製成
   purchase-marker.js / purchase-plugin.js 並在這支之前載入。

   產品（兩邊商店同 ID，需先在 App Store Connect / Play Console 建立）：
   - org.eu.daizuo.shuya.noads     非消耗型 NT$150（首週特價 NT$90 顯示）
   - org.eu.daizuo.shuya.coins500  消耗型 NT$30  → 500 賺錢
   - org.eu.daizuo.shuya.coins1800 消耗型 NT$90  → 1,800 賺錢
   - org.eu.daizuo.shuya.coins4000 消耗型 NT$180 → 4,000 賺錢

   入帳：交易 approved 後呼叫遊戲本體的 window.__grantNoAds() /
   window.__grantCash(n)，再 transaction.finish()（消耗型 finish 會
   consume，之後才能再買；非消耗型 finish 完成交易）。
   無後端收據驗證：本遊戲無伺服器，靠商店交易狀態＋本機旗標；
   永久去廣告另存 localStorage noAdsOwned，啟動時與 owned 狀態同步。
   ========================================================================== */
(function () {
  'use strict';

  var PRODUCTS = [
    { id: 'org.eu.daizuo.shuya.noads', type: 'non consumable', coins: 0 },
    { id: 'org.eu.daizuo.shuya.coins500', type: 'consumable', coins: 500 },
    { id: 'org.eu.daizuo.shuya.coins1800', type: 'consumable', coins: 1800 },
    { id: 'org.eu.daizuo.shuya.coins4000', type: 'consumable', coins: 4000 },
    { id: 'org.eu.daizuo.shuya.coins9000', type: 'consumable', coins: 9000 }
  ];
  var COINS_BY_ID = {};
  PRODUCTS.forEach(function (p) { COINS_BY_ID[p.id] = p.coins; });

  function toast(msg) {
    if (typeof window.showToast === 'function') window.showToast(msg);
  }

  var ShuyaStore = {
    ready: false,
    products: PRODUCTS.map(function (p) { return p.id; }),
    purchase: function () { toast('商店載入中，請稍後再試'); return Promise.resolve(false); },
    restorePurchases: function () { toast('商店載入中，請稍後再試'); return Promise.resolve(false); },
    isNoAdsOwned: function () {
      try { return localStorage.getItem('noAdsOwned') === '1'; } catch (e) { return false; }
    }
  };
  window.ShuyaStore = ShuyaStore;

  /* 只在原生 App 環境執行；網頁版保留上面的 stub（遊戲本體會先擋下提示）。 */
  if (!window.IS_NATIVE) return;

  function detectPlatform() {
    try {
      if (window.Capacitor && typeof window.Capacitor.getPlatform === 'function') {
        return window.Capacitor.getPlatform();
      }
    } catch (e) { /* 落到 UA 判斷 */ }
    return /iPhone|iPad|iPod/i.test(navigator.userAgent || '') ? 'ios' : 'android';
  }

  function init() {
    var Cdv = window.CdvPurchase;
    if (!Cdv || !Cdv.store) {
      console.log('[ShuyaStore] CdvPurchase 未載入，內購不可用');
      return;
    }
    /* 確保原生插件已註冊到 Capacitor.Plugins.PurchasePlugin（store.js 靠它通訊） */
    try {
      if (window.Capacitor && typeof window.Capacitor.registerPlugin === 'function'
          && !(window.Capacitor.Plugins && window.Capacitor.Plugins.PurchasePlugin)) {
        window.Capacitor.registerPlugin('PurchasePlugin');
      }
    } catch (e) { /* 已註冊或環境不支援，忽略 */ }

    var store = Cdv.store;
    var platform = detectPlatform() === 'ios'
      ? Cdv.Platform.APPLE_APPSTORE
      : Cdv.Platform.GOOGLE_PLAY;

    store.register(PRODUCTS.map(function (p) {
      return {
        id: p.id,
        type: p.type === 'consumable' ? Cdv.ProductType.CONSUMABLE : Cdv.ProductType.NON_CONSUMABLE,
        platform: platform
      };
    }));

    /* 交易核准 → 入帳 → finish。恢復購買也會走這裡（非消耗型）。 */
    store.when().approved(function (transaction) {
      var granted = false;
      (transaction.products || []).forEach(function (prod) {
        if (prod.id === 'org.eu.daizuo.shuya.noads') {
          if (typeof window.__grantNoAds === 'function') window.__grantNoAds();
          granted = true;
        } else if (COINS_BY_ID[prod.id]) {
          if (typeof window.__grantCash === 'function') window.__grantCash(COINS_BY_ID[prod.id]);
          else if (typeof window.__grantCoins === 'function') window.__grantCoins(COINS_BY_ID[prod.id]);
          granted = true;
        }
      });
      console.log('[ShuyaStore] 交易核准', transaction.transactionId, 'granted=' + granted);
      transaction.finish();
    });

    store.error(function (err) {
      console.log('[ShuyaStore] 商店錯誤', err && err.code, err && err.message);
      /* 使用者取消（code 6777003 / PAYMENT_CANCELLED）不跳提示 */
      if (err && err.code !== Cdv.ErrorCode.PAYMENT_CANCELLED) {
        toast('購買未完成，請稍後再試');
      }
    });

    ShuyaStore.purchase = function (productId) {
      var product = store.get(productId, platform);
      if (!product) { toast('商品載入中，請稍後再試'); return Promise.resolve(false); }
      if (productId === 'org.eu.daizuo.shuya.noads' && product.owned) {
        if (typeof window.__grantNoAds === 'function') window.__grantNoAds();
        return Promise.resolve(true);
      }
      var offer = product.getOffer();
      if (!offer) { toast('商品尚未開賣，請稍後再試'); return Promise.resolve(false); }
      return offer.order().then(function (err) {
        if (err) {
          console.log('[ShuyaStore] order 失敗', err.code, err.message);
          if (err.code !== Cdv.ErrorCode.PAYMENT_CANCELLED) toast('購買未完成，請稍後再試');
          return false;
        }
        return true; /* 入帳在 approved 回呼 */
      });
    };

    ShuyaStore.restorePurchases = function () {
      toast('正在恢復購買…');
      return store.restorePurchases().then(function (err) {
        if (err) {
          console.log('[ShuyaStore] 恢復購買失敗', err.code, err.message);
          toast('恢復購買失敗，請稍後再試');
          return false;
        }
        var product = store.get('org.eu.daizuo.shuya.noads', platform);
        if (product && product.owned) {
          if (typeof window.__grantNoAds === 'function') window.__grantNoAds();
        } else {
          toast('沒有找到可恢復的購買');
        }
        return true;
      });
    };

    store.initialize([platform]).then(function () {
      ShuyaStore.ready = true;
      console.log('[ShuyaStore] 商店已初始化（' + platform + '）');
      /* 啟動同步：已擁有永久去廣告就套用（重裝/換機後靠 owned 狀態拿回） */
      var product = store.get('org.eu.daizuo.shuya.noads', platform);
      if (product && product.owned && !ShuyaStore.isNoAdsOwned()) {
        if (typeof window.__grantNoAds === 'function') window.__grantNoAds();
      }
    }).catch(function (e) {
      console.log('[ShuyaStore] 商店初始化失敗', e);
    });
  }

  if (document.readyState === 'loading') {
    document.addEventListener('DOMContentLoaded', init);
  } else {
    init();
  }
})();
