#!/bin/sh
# Xcode Cloud post-clone: Capacitor 網頁資產準備（與 codemagic.yaml ios-release 同步驟）
set -e
cd "$CI_PRIMARY_REPOSITORY_PATH/capacitor"
brew install node@24 || brew install node
export PATH="$(brew --prefix node@24 2>/dev/null)/bin:$PATH"
npm ci || npm install
node scripts/prepare-www.js ../index.html
cp ../privacy.html www/ 2>/dev/null || true
for f in www/index.html www/head-uncle.glb www/assets/faces.json www/assets/voice/classic-clear.mp3 www/privacy.html www/three.min.js; do
  test -s "$f" || { echo "必備資產缺失：$f"; exit 1; }
done
npx cap sync ios
node scripts/patch-mediation.js ios
cd ios/App
agvtool new-marketing-version 1.10
# Xcode Cloud CI_BUILD_NUMBER 從 1 起；+168 => 首包 169 (>167 已送審)，之後遞增
agvtool new-version -all $((CI_BUILD_NUMBER + 168))
