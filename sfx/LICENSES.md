# SFX 授權與來源（2026-12-15 備製）

全部 **CC0 1.0 Universal**（可商用、免署名、可改作）。處理方式統一：ffmpeg 裁頭尾靜音（-45dB 門檻）、上限 0.79s、50Hz 高通、峰值正規化至 -1.0 dB、頭 3ms／尾 25ms 淡入淡出防爆音、輸出 WAV PCM s16le 44.1kHz mono（不用 MP3，避免編碼延遲讓啵聲對不準手勢）。

| 檔案 | 用途 | 來源檔 | 原作／作者 | 授權 | 時長 | 大小 | 峰值／平均 | 增益 |
|---|---|---|---|---|---|---|---|---|
| squeeze.wav | 擠壓濕聲（主力） | freesound-515619-preview.mp3 | Splat/Squish 2，mrickey13（Freesound #515619） | CC0 | 0.390s | 34,484 B | -1.0／-20.0 dB | +2.6 dB |
| squeeze2.wav | 擠壓濕聲（備選，較響較黏） | freesound-442772-preview.mp3 | Slime Squish，qubodup（Freesound #442772） | CC0 | 0.393s | 34,768 B | -1.0／-15.2 dB | +0.8 dB |
| pop.wav | 啵（大膿包，濕泡版） | pop-large-bubble.wav | Wyzowl SFX Kit | CC0 | 0.155s | 13,848 B | -1.0／-12.8 dB | +9.7 dB |
| pop2.wav | 啵（中小粉刺） | pop-medium-bubble.wav | Wyzowl SFX Kit | CC0 | 0.091s | 8,224 B | -1.0／-13.0 dB | +10.0 dB |
| suction.wav | 吸頭貼上／拔起 | freesound-386885-preview.mp3 | Suction Cup，michorvath（Freesound #386885） | CC0 | 0.107s | 9,524 B | -1.0／-17.8 dB | +2.6 dB |
| suction2.wav | 吸出完成啵 | freesound-523687-preview.mp3 | Suction Pop，JoBot__（Freesound #523687） | CC0 | 0.062s | 5,558 B | -1.0／-17.2 dB | +1.3 dB |
| peel.wav | 撕粉刺貼（膠帶撕起） | props-tape.wav | Wyzowl SFX Kit | CC0 | 0.567s | 50,200 B | -1.0／-19.6 dB | +12.2 dB |
| peel2.wav | 撕貼／粉刺絲拉伸層（非膠帶聲，是拉伸聲，疊在 peel 下） | transform-stretch.wav | Wyzowl SFX Kit | CC0 | 0.569s | 50,324 B | -1.0／-13.1 dB | +16.9 dB |

來源頁：
- Wyzowl SFX Kit：https://github.com/wyzowl/sfx-kit （CC0 原文存於 ~/workspace/game-apps/effects-search/licenses/sfx-kit-CC0.txt）
- Freesound：https://freesound.org/s/515619/ 、https://freesound.org/s/442772/ 、https://freesound.org/s/386885/ 、https://freesound.org/s/523687/

## 誠實注意事項
- Freesound 四檔用的是 preview MP3（squeeze 兩檔 24kHz、suction 兩檔 44.1kHz），不是原 WAV；上架前建議登入 Freesound 下原檔重做同流程，音質上限才完整。Wyzowl 四檔是 48kHz WAV 原檔，可直接上線。
- suction.wav 原檔 0.66s 中真正有聲只有約 0.11s（前 0.21s 靜音、後段靜音），裁完就是短促吸盤聲；吸力持續段仍需合成低頻噪聲補，不靠這檔撐。
- peel2.wav 增益 +16.9 dB 才到 -1dB，原檔偏小聲，底噪會一起放大，疊層時建議音量壓低用。
- 挑選依據是 effects-search 的名稱／描述／波形／峰值量測，未實際耳聽；整合前請試聽 audition-demo 或直接播這 8 檔確認手感。
- 未改 index.html，未整合進遊戲；整合時建議 Web Audio decodeAudioData 預載，pop 依粉刺大小分級（pop2 小／pop 大）。
