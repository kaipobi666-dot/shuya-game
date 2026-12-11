/* ============================================================================
   遊戲舒壓 — 商店訂閱／內購接線位置（App 版專用）
   ----------------------------------------------------------------------------
   由 scripts/prepare-www.js 在打包時注入 App 版的 index.html。
   現況：Play 商品尚未建立、尚未接 RevenueCat / Play Billing，
   所以這裡只有接線位置，不做任何真的購買流程，也絕對不做假購買。
   接通後要做的事（見 README）：
   1. Play Console 建立商品 shuya_pro_monthly（NT$90／月）、shuya_pro_yearly（NT$690／年）
   2. 接 RevenueCat（@revenuecat/purchases-capacitor）或 Play Billing，
      在 purchasePro() 呼叫真的購買，成功後才解鎖 Pro
   3. restorePurchases() 呼叫真的恢復購買
   ========================================================================== */
(function () {
  'use strict';

  var PRODUCTS = {
    monthly: 'shuya_pro_monthly', // NT$90／月（Play Console 待建立）
    yearly: 'shuya_pro_yearly'    // NT$690／年（Play Console 待建立）
  };

  function notReady() {
    if (typeof window.showToast === 'function') {
      window.showToast('正式訂閱尚未開通：需先在 Play Console 建立商品並接通內購');
    }
    console.log('[ShuyaStore] 內購尚未接通（缺 Play 商品 + RevenueCat/Play Billing）。');
  }

  window.ShuyaStore = {
    ready: false, // 內購接通後才變 true
    products: PRODUCTS,
    /* 真的購買：目前未接通，只提示，不扣款、不解鎖、不做假流程。 */
    purchasePro: function (plan) {
      console.log('[ShuyaStore] purchasePro 尚未接通，plan=', plan);
      notReady();
      return Promise.resolve(false);
    },
    /* 恢復購買：目前未接通，只提示。 */
    restorePurchases: function () {
      console.log('[ShuyaStore] restorePurchases 尚未接通');
      notReady();
      return Promise.resolve(false);
    },
    /* 是否為 Pro：目前永遠 false（網頁版試用 proTrial 不走這裡）。 */
    isPro: function () { return false; }
  };
})();
