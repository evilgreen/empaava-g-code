# Group 5 | 實驗重現指南

**GitHub　[https://github.com/evilgreen/empaava-g-code](https://github.com/evilgreen/empaava-g-code)**

助教若已解壓縮 `group5.zip`，請進入 `C_Demonstration_and_Supporting_Materials/code/`。這裡與交件時的公開程式庫一致。以下指令都從含 `reproduce.py` 的根目錄執行。從 GitHub 取得程式可使用以下指令。

```bash
git clone https://github.com/evilgreen/empaava-g-code.git
cd empaava-g-code
```

## 1. 先重算報告中的結果

已測試 Python 3.12。使用獨立環境時先啟用該環境。安裝 NumPy 後可離線執行，無需 GPU、網路服務或模型。腳本只讀取隨附資料，結果顯示於終端機。

```bash
python -m pip install numpy==2.3.5
python reproduce.py
```

最後會顯示 `PASS`。任何比對失敗都會以非零代碼結束。也能在指令後加 `--only review`、`--only motion` 或 `--only render` 單獨檢查。單獨執行 review 或 render 只需要 Python 標準函式庫。

| 報告位置 | 重算或核對方式 | 可核對的結果 |
|---|---|---|
| 第 4 頁，表 I | [校正介面測試](reproduction/tools/check_review.py) 以合成資料替代外部服務。表中觀察值由[人工紀錄](reproduction/data/review_cases.csv)列出。 | 確認原始輸入、使用者更正、聲學標籤保留和缺欄位處理。四份分析的語意請對照交件包 C 的原截圖。 |
| 第 5 頁，表 II | [從量測視窗重算](experiments/evaluate_motion/recompute.py)，再以[逐片摘要](reproduction/tools/verify_results.py)交叉驗證 | 30 句、60 組、120 支影片。絕對偏移 93 → 39 ms，D₀ 14.71 → 11.63，C₀ 0.750 → 3.455，嘴形動作 MAE 5.66 → 4.59。 |
| 第 6 頁，表 III | [純時間位移對照](reproduction/data/lag_profiles.csv)與[嘴形統計](reproduction/data/shape_controls.csv) | 延後 80 ms 可解釋大部分 D₀ 改善。雙唇音唇縫誤差仍由延後版的 13.09 降至 G 的 6.80。 |
| 第 7 頁，表 IV | [重算解析度結果](reproduction/tools/verify_resolution.py) | 20 次執行，880 筆逐幀計時，132 筆畫質比較。R60 平均 1.898 秒，節省 57.16%，SSIM 0.9830。 |
| 第 8、10、11 頁，表 V、VI、VII | [開發實驗、分段時間與角色比較](reproduction/tools/verify_supplement.py) | 分別核對開發集消融、每句額外 0.402 秒和 4 位角色共用的 10 句。 |

嘴形主表從 9,638 個同步視窗和兩版合計 5,142 筆音素誤差重算。先平均同一句的角色，再平均 30 句。信賴區間依單角色及四角色兩組重抽台詞 10,000 次，種子 42。若要另存逐片結果，可執行 `python experiments/evaluate_motion/recompute.py --out recomputed.csv`，輸出檔名須為新檔。

此步從既有量測值開始。要從原始像素、聲音重新執行模型或量測 GPU 耗時，請依下列各節準備相應環境。三項實驗可分開重跑。

## 2. 使用者校正

- **離線**　`python reproduce.py --only review` 會核對 7 個模組檔案及 3 項介面行為。模擬服務不預測情緒。
- **錄音與模型**　依 [UPSTREAM.md 第 1、6 節](UPSTREAM.md) 安裝感知模型、容器及校正模組，再依 [Booth 操作說明](modules/user_review/README.md) 啟動 A 和 B 站。使用同一模型及端點。請用自己的 API 金鑰並確認測試資料可傳給該服務。
- **比較設計**　針對同一情境分別嘗試直接分析、只修正辨識文字、補充感受、澄清擔心的原因。檢查情緒、事件、原因、回覆策略四欄是否一致。保存每次的 request、perception_input、result 等 JSON 供本機核對。
- **限制**　原實驗為四次獨立錄音。原錄音與請求 JSON 未隨附。B2 補充的「緊張、期待」來自小組實驗紀錄。重新錄製和外部模型更新都可能改變答案。

## 3. 嘴形控制與影片

### 3.1 安裝控制器，先做 CPU 測試

在新的 Python 3.12 環境安裝。這些測試以合成輸入檢查程式介面與輸出，無須角色權重。

```bash
python -m pip install .
python -I -m unittest discover -s tests -v
python -I -m unittest discover -s experiments/lip_motion -p "test_*.py" -v
python experiments/evaluate_motion/test_measurements.py
```

**已經有自己的 WAV、逐字稿和 FLAME 原始動作**可直接看 [G 版操作說明](操作說明.md) 第 3、4 步。要重新做報告的 30 句固定音色實驗，請依序執行以下步驟。範例先用第 27 句的 Evan Hart（配對 1545），對應報告第 6 頁圖 5。

### 3.2 取得台詞和角色設定

使用 Linux / Bash，`python` 為前一步裝好 G 的 Python。先依 [UPSTREAM.md](UPSTREAM.md) 設定 `CODE`、`SYSTEM`、`EV_PY`、`DT_PY`、`GS_PY`。只產生文字時只需上游原始碼、角色設定和英文字典。建立新的工作目錄，請勿將生成物提交到 Git。

```bash
cd "$CODE"
export G_PY="$(python -c 'import sys; print(sys.executable)')"
export WORK="$(mktemp -d)"
echo "$WORK"
curl -fL https://huggingface.co/datasets/ZhangHanXD/AvaMERG/resolve/main/test.json -o "$WORK/test.json"
"$G_PY" tools/prepare_case.py text --system "$SYSTEM" --dataset "$WORK/test.json" --inputs "$WORK/inputs" --case 1545
```

[AvaMERG 資料來源](https://huggingface.co/datasets/ZhangHanXD/AvaMERG/tree/main)只需 `test.json`。程式以 [cases.csv](experiments/lip_motion/cases.csv) 的 source 找到 conversation_id，取第一輪回覆，核對台詞指紋和固定音色。原實驗 60 筆合成輸入已逐一比對。第 1545 組使用聲音 6224，原始長度 132 個有效影格。前 20 句各 1 角色，後 10 句各 4 角色。若要跑 60 組，請在**新的**工作目錄將各步驟的 `--case 1545` 都替換為 `--all`。

### 3.3 合成語音及原版動作

依 [上游環境說明](UPSTREAM.md) 備妥模型及 CUDA。EmotiVoice 用 CPU 生成 16 kHz WAV，再重取樣到 24 kHz。DEEPTalk 以種子 42、關閉抽樣的設定推論。合併時使用角色模板、零時間偏移、平滑視窗 1、表情與下巴倍率 1，保留共同的 B0 動作。

```bash
CUDA_VISIBLE_DEVICES="" "$EV_PY" tools/prepare_case.py voice --system "$SYSTEM" --inputs "$WORK/inputs" --case 1545
"$DT_PY" tools/prepare_case.py motion --system "$SYSTEM" --inputs "$WORK/inputs" --case 1545
```

每個 `inputs/<clip_id>/` 會有 `spoken.txt`、`prompt.txt`、`speech.wav`、`flame_motion.npz`。語音程式會回報 WAV 是否逐位元組相同。若不同，請將新結果視為重跑值，兩版仍共用同一份 WAV。

### 3.4 產生配對動作和同音軌 MP4

先依[校準姿勢說明](experiments/lip_motion/SETUP.md)準備 `poses.npz`，再將下方路徑換成本機實際檔案。公開版含同音素統計與控制參數，七組原始校準姿勢需另外準備。改用自選姿勢可重跑同一方法，動作數值會受到影響。

```bash
export EMPAAVA_G_POSES="/path/to/poses.npz"
"$G_PY" experiments/lip_motion/replay.py --inputs "$WORK/inputs" --case 1545 --output "$WORK/pairs"
"$GS_PY" tools/render_pair.py --system "$SYSTEM" --pairs "$WORK/pairs" --output "$WORK/videos" --case 1545 --check
"$GS_PY" tools/render_pair.py --system "$SYSTEM" --pairs "$WORK/pairs" --output "$WORK/videos" --case 1545
```

`--check` 只核對檔案和 WAV 格式。實際渲染會直接使用上游 Gaussian 匯出器、預設相機和 FFmpeg，依原實驗順序輸出 550 × 802、25 fps 的兩支影片。輸出為 `videos/dia91545utt1_6224/{B0,G}/final_video.mp4` 及共用的 `speech.wav`。程式會檢查影格數並比對兩支影片解碼後的音軌。

### 3.5 重新量測新影片

依[原片評估說明](experiments/evaluate_motion/README.md)準備獨立評估環境、SyncNet、MediaPipe 和 CREMA-D 參考資料。用原尺寸 MP4 和原始 WAV，勿拿裁切、左右並排或簡報影片代替。該指南提供單組及整批評估方式。若沿用上節的工作目錄，60 組評估參數為 `--runs "$WORK/videos" --texts "$WORK/inputs"`。

本組以原始封存輸入重跑 60 組 G，7,024 個動作幀與原有表情和下巴數值相同。其中 6,905 幀在語音範圍內。這次檢查重用了既有語音與 B0。原始檔、個別姿勢及外部模型沒有打包，未在全新 GPU 環境重跑所有影片。

## 4. 渲染速度與畫質

`python reproduce.py --only render` 可由[原實驗量測](experiments/resolution_optimization/results/)重算表 IV。重跑時依 [UPSTREAM.md](UPSTREAM.md) 準備 Gaussian 環境，按[解析度實驗步驟](experiments/resolution_optimization/README.md)啟動本機渲染服務，再指定角色 306 的自備動作和相機，或用指南中的合成範例產生新的 44 幀測試。各解析度 5 次，每次先暖機 5 幀。畫質取第一輪原始 PNG 與 R100 逐幀比較。

原始 44 幀的動作與相機檔、渲染伺服器的 GPU 型號未留存於交件資料。更換輸入或硬體後可比較相對趨勢，無法保證原始秒數及畫質分數相同。這裡的時間只涵蓋渲染請求至 PNG 輸出。

## 5. 資料與授權

模型、語音、個別姿勢與原始影片皆由使用者自行取得有權使用的版本。請參閱[來源說明](SOURCES.md)。重算報告結果只需第 1 節。環境說明和新生成指令供需要檢查模型的讀者使用。
