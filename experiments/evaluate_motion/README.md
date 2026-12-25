# 重算嘴形與影音同步指標

本目錄對應小組報告第 5 頁表 II。要核對報告數字，請先執行第一節。要在自己的影片上重新量測，請使用第二節。所有指令從程式庫根目錄執行。若使用交件包，請先進入 `code/`。

## 1. 從匿名量測值重算 120 支影片的四項指標

只需 Python 與 NumPy。使用 Python 3.12、NumPy 2.3.5 驗證。無需模型、角色、影片及 GPU。

```bash
python -m pip install numpy==2.3.5
python experiments/evaluate_motion/recompute.py
```

程式先用 [scores/](scores/) 的資料算出各影片分數、逐句平均和分層信賴區間，再讀取 [metrics.csv](../../reproduction/data/metrics.csv) 及 [summary.csv](../../reproduction/data/summary.csv) 核對。要另存逐片數值，可加上 `--out measured.csv`，指定一個尚不存在的檔名。

| 指標 | B0 | G | 解讀 |
|---|---:|---:|---|
| 絕對同步偏移量（ms）↓ | 93.0000 | 39.0000 | 平均特徵距離最小時需位移的時間 |
| SyncNet D0 ↓ | 14.7140 | 11.6344 | 不改播放時間時的平均音畫特徵距離 |
| SyncNet C0 ↑ | 0.7501 | 3.4548 | 原時序相較其他位移的辨識優勢 |
| Lip motion MAE ↓ | 5.6597 | 4.5850 | 嘴唇開合的逐步變化和真人參考的平均絕對差 |

- `windows.csv.gz` 有 9,638 筆有效視窗。每筆提供影片編號、版本及影片相對聲音位移 −10 到 +10 幀的 21 個距離。對各位移沿時間平均，找出最小值的位置，取絕對值乘 40 ms 得偏移量。零位移距離的平均即 D0。C0 先在每個視窗取其他 20 個距離的中位數，減去當下距離，再對視窗平均。
- `changes.csv.gz` 有 5,142 筆有效音素，每版 2,571 筆。每筆提供影片編號、版本及四個時間步的誤差。每一步先比較生成與真人的有號唇縫增量，取絕對值，再跨可用的參考講者平均。把四步及各音素等權平均得到每支影片的 MAE。
- 兩檔均按數值排序，移除原始時間順序。資料只有距離及跨講者平均誤差，無影片、錄音、逐字稿、個人軌跡或模型特徵向量。這一步驗證的是量測後的計算，無法用它檢查原始臉部追蹤或音素定位。
- 每組共用角色與音軌，兩版本一對。前 20 句各一組，後 10 句各四組。先對同句角色平均，再對 30 句等權平均。G 減 B0 的 95% 區間按這兩群分層、成句重抽 10,000 次，亂數種子為 42。
- 可另執行 `python experiments/evaluate_motion/test_measurements.py`，用合成數值驗證正負四幀位移、C0 排除零位移、音素取樣邊界及開合方向。

## 2. 從自行取得的原始影片重新量測

需有權使用的 B0 與 G 原始單人 MP4，各 550 × 802、25 fps、相同音軌，以及同一次生成的 24 kHz 單聲道 PCM16 WAV 與實讀英文逐字稿。請參考[生成說明](../lip_motion/SETUP.md)。剪輯示範、並排影片或縮放後的成片無法替代原始影片。新生成的輸入、軟體版本及模型推論可能使結果與報告不同。

### 準備環境與模型

請在獨立 Python 3.12 環境安裝本專案。SyncNet 使用 PyTorch、OpenCV 及 python_speech_features。唇縫追蹤使用 MediaPipe。下列範例安裝兩條路徑使用的套件，MediaPipe 會安裝含 cv2 的 opencv-contrib-python。

```bash
python -m pip install . torch==2.8.0 python_speech_features==0.6 mediapipe==0.10.32
```

| 量測項目 | 另備檔案 |
|---|---|
| SyncNet | [SyncNetModel.py](https://raw.githubusercontent.com/joonson/syncnet_python/907c0b579c2e2d83f0eae1b2ac9e720cde4e5623/SyncNetModel.py) 及 [syncnet_v2.model](https://www.robots.ox.ac.uk/~vgg/software/lipsync/data/syncnet_v2.model)，放在同一個目錄。請保留來源檔位元組。 |
| Lip motion MAE | [Face Landmarker float16 v1](https://storage.googleapis.com/mediapipe-models/face_landmarker/face_landmarker/float16/1/face_landmarker.task) 及 [CREMA-D 原始資料](https://github.com/CheyneyComputerScience/CREMA-D/tree/1658cd342dff90010aa843eaeebd53610a08b1dc) 的指定影片與英文腳本。 |

[量測程式](from_video.py) 會先核對模型與 SyncNet 原始碼的 SHA-256。程式不連網，請依各來源的使用條件自行備妥資源。原始測試使用 CPU PyTorch 2.8.0 及 OpenCV 4.12.0。套件管理器可能安裝其他相容的 OpenCV 版本。

### 只量測同步性

假設目前資料夾下的 `sample/` 有兩支原片與合成前端輸出的 WAV，`models/` 內有兩份 SyncNet 檔案。以下路徑均可替換。

```bash
python experiments/evaluate_motion/from_video.py score --b0 sample/B0.mp4 --g sample/G.mp4 --wav sample/speech.wav --sync-dir models --out sync.csv
```

每支影片用原始 WAV 時長向下取整的幀數，排除兩端各五幀，再取五幀視窗。從原圖裁切橫向 0–549、縱向 190–739 像素，縮至 224 × 224 BGR。從 MP4 內的音軌重採樣至 16 kHz，每段取 20 幀 MFCC。保留 ±10 幀位移都完整且至少 20 個視窗的影片。D0、C0 採用原時序定義，與最佳位移下的距離及信心不同。

### 建立留出講者參考，再量測嘴形

1. 準備 CREMA-D 的 `VideoFlash/`。評估講者為 1007、1015、1023、1031、1039、1047、1055、1063。每人使用 IOM、MTI、ITS、IWL、TAI、DFA、IWW 七句中性影片，檔名格式為 `1007_IOM_NEU_XX.flv`。
2. 原實驗的 IWW 依講者編號共用同一個 PocketSphinx 解碼器。為重建其處理順序，還需 1001–1065 之間除 1009 外所有奇數編號的 IWW 中性影片。含前述 56 支共 80 支，其中額外 24 支只供解碼，不加入評估參考。
3. 在 `scripts/` 中依該資料集公布的腳本準備七個 UTF-8 文字檔，例如 `IOM.txt`、`IWW.txt`，每個檔案只放對應的一句英文。原始腳本與錄音不隨專案提供。以下命令在本機建立 `refs.npz`，請妥善保管，不要提交到公開倉庫。

```bash
python experiments/evaluate_motion/from_video.py reference --crema VideoFlash --scripts scripts --face-model models/face_landmarker.task --out refs.npz
python experiments/evaluate_motion/from_video.py score --b0 sample/B0.mp4 --g sample/G.mp4 --wav sample/speech.wav --text sample/spoken.txt --face-model models/face_landmarker.task --refs refs.npz --out motion.csv
```

用嘴唇中心點 13、14 的距離除以眼外角 33、263 的距離，再乘 205。以每個音素中點提前 40 ms 為中心，間隔 40 ms 線性內插五個唇縫值，排除首尾缺樣的視窗。真人同音素先在同一講者內逐點取中位數，只保留至少四位講者的音素，原實驗共 33 種。第二個指令加上 `--sync-dir models` 即可在同一次量測計算四項指標。

### 完整重跑 60 組

依 [cases.csv](../lip_motion/cases.csv) 準備 60 份資料夾。每組在 `rendered/<clip_id>/` 下放 `B0/final_video.mp4`、`G/final_video.mp4`、`speech.wav`。逐字稿放在 `sources/<clip_id>/spoken.txt`。程式會核對同組兩片解碼後的音軌是否一致，輸出逐片分數及逐句等權統計。請指定尚不存在的輸出檔。

```bash
python experiments/evaluate_motion/from_video.py score --runs rendered --texts sources --face-model models/face_landmarker.task --refs refs.npz --sync-dir models --out all_scores.csv
```

本次交件重新核對了第一節全部數值。另以第 1501 組兩支原片重新偵測唇縫，搭配原實驗留存的真人追蹤資料，42 個有效音素的 MAE 為 5.52947 與 3.91662。未重新下載 SyncNet 權重或從 80 支原始資料重建參考。
