# Q版模型授權記錄（測試專案）

下載日期：2026-12-29。來源 Mint 免費模型庫，授權 CC0 1.0 Universal（公有領域，可商用、免標名、可修改再散布）。

| 檔案 | 來源頁 | 下載 | 大小 bytes |
|---|---|---|---|
| chibi-girl-character.glb | https://mint.gg/free-3d-models/chibi-girl-character | https://mint.gg/free-3d-models/download/chibi-girl-character.glb | 1,324,476 |
| chibi-boy-character.glb | https://mint.gg/free-3d-models/chibi-boy-character | https://mint.gg/free-3d-models/download/chibi-boy-character.glb | 1,459,384 |
| chibi-anime-catgirl.glb | https://mint.gg/free-3d-models/chibi-anime-catgirl | https://mint.gg/free-3d-models/download/chibi-anime-catgirl.glb | 1,471,976 |

三檔皆 glTF binary v2、單一 mesh、貼圖內嵌、無骨骼動畫。只用於 q-test 測試專案，正式版未使用。

## GNM 可愛版（2026-12-29 試作）
Google GNM 程式碼與 v4.0 模型權重 Apache License 2.0，可商用。來源：https://github.com/google/gnm ；授權頁 https://mint.gg/3d-model-licenses 為 Mint 說明（GLB 本身無授權欄位，故模型頁連結與檔案一起留存）。
Q版-GNM圓圓使用既有新世代 GNM 真網格（assets/faces.bin，faces 0/3 blend）加可愛參數（大頭圓臉短下巴），未新增模型檔。只用於 q-test 測試專案，正式版未使用。

## Mint 擴客人（2026-12-29）
同上 CC0 1.0 Universal，可商用、免標名；模型頁連結與檔案一起留存。

| 檔案 | 來源頁 | 下載 | 大小 bytes |
|---|---|---|---|
| cute-chibi-boy-character.glb | https://mint.gg/free-3d-models/cute-chibi-boy-character | https://mint.gg/free-3d-models/download/cute-chibi-boy-character.glb | 1,391,864 |
| chibi-girl-in-hoodie.glb | https://mint.gg/free-3d-models/chibi-girl-in-hoodie | https://mint.gg/free-3d-models/download/chibi-girl-in-hoodie.glb | 1,339,780 |
| cute-cartoon-character.glb | https://mint.gg/free-3d-models/cute-cartoon-character | https://mint.gg/free-3d-models/download/cute-cartoon-character.glb | 1,440,768 |

三檔皆 glTF binary v2、貼圖內嵌、無骨骼動畫。只用於 q-test 測試專案，正式版未使用。

## OpenGame 騎士/法師（2026-12-30）
來源 OpenGame Game Character Database（https://opengame.io/gcd），授權原文 https://github.com/opengamehq/game-character-database/blob/main/LICENSE.md（2026-12-26 生效）：可用於自己製作的遊戲（含販售、瀏覽器遊戲、免標名、可修改）；不可單獨散布/販售角色檔案、不可放入素材包或模型庫。本專案只把減面後模型內嵌於 q-test 遊戲使用，不提供檔案下載。
- opengame-knight.glb：Tobias Pennywhistle（https://opengame.io/gcd/tobias-pennywhistle），原始 191,050 三角面/11.13MB，減面後 32,623 面/1,516,532 bytes。
- opengame-mage.glb：Tockley Chimewell（https://opengame.io/gcd/anime-magical-clock-apprentice-tock），原始 200,809 三角面/13.08MB，減面後 56,626 面/2,995,892 bytes。
減面方法：meshoptimizer weld+simplify（ratio 0.08/error 0.02，UV 接縫為下限；simplifySloppy 會碎面已棄用、quantization 會壞鼻子採樣已棄用），剝骨骼權重（靜態客人）、只留 baseColor 貼圖 WebP（騎士 1024、法師 512）。只用於 q-test，正式版未使用。

### 移除記錄（2026-12-30）
使用者判定騎士/法師風格不適合擠痘痘溫和美容院版，已自 q-test 移除：opengame-knight.glb、opengame-mage.glb 與縮圖 q-knight.jpg、q-mage.jpg 不再隨 q-test 出貨，溫和客人回到 Mint CC0 6 位。本節授權記錄保留備查。稻草人專案的 OpenGame 騎士/法師敵人保留，不受此移除影響。
