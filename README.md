# DIP Final Project · Group 5 · EmpaAva

**公開程式庫　[https://github.com/evilgreen/empaava-g-code](https://github.com/evilgreen/empaava-g-code)**

[重現指南](REPRODUCE.md) · [下載公開程式與量測資料](https://github.com/evilgreen/empaava-g-code/archive/refs/heads/main.zip) · [上游模型與環境](UPSTREAM.md)

## 助教查閱方式

課程交件檔 `group5.zip` 依 1112 說明分為三部分。GitHub 提供 C 中 `code/` 的內容。簡報、報告、影片及截圖請在課程交件包查閱。

| 部分 | 交件內容 | 建議查看 |
|---|---|---|
| A · Final Presentation | 18 頁離線 PowerPoint | 第 2 頁播放系統介紹，第 11 頁比較四種解析度，第 13 頁可分別播放左右兩支嘴形對照影片。 |
| B · Final Report | 13 頁英文 PDF | 第 1 頁為系統架構，第 4 至 7 頁為三項研究結果，第 8 頁為消融與串接條件，第 10 至 11 頁為補充實驗和限制，第 12 頁為 FLAME 參數修正與 *so* 的嘴形對照。 |
| C · Demonstration and Supporting Materials | 四張校正截圖、十支影片、閉唇示意圖、原始碼、設定、量測值及重算腳本 | 課程 ZIP 請先進入 `C_Demonstration_and_Supporting_Materials/code/`。GitHub 下載者從本目錄直接執行。 |

### 用 CPU 重算數據

在 Python 3.12 環境執行下列兩行。只需 NumPy，無須安裝 GPU 模型或提供 API 金鑰。

```bash
python -m pip install numpy==2.3.5
python reproduce.py
```

看到 `PASS` 代表離線檢查通過。程式從匿名視窗資料重算 60 組 B0/G 影片的四個指標，核對表 II 至 VII 的彙總及解析度量測。表 I 由原始截圖人工核對，另有離線程式測試校正欄位的傳遞。[逐表依據及預期結果](REPRODUCE.md)列有單項指令。

若要重新生成影片，請依[重現指南第 3 節](REPRODUCE.md)取得上游模型與角色、準備校準姿勢，再從第 1545 組開始。完整原始錄音、個別姿勢、角色及模型未放入公開庫。重跑時使用的輸入和硬體會影響結果。

## 研究內容

本專案研究 EmpaAva 虛擬人對話的三個環節。說話者可以在分析前校正辨識結果，角色可依發音調整嘴形，渲染器則可用不同解析度輸出影片。三項實驗各有自己的輸入與評估方式，可分開執行。

[使用者校正模組](modules/user_review/README.md) · [G 版安裝與操作](操作說明.md) · [整合範例](examples/empaava_hook.py) · [G 版驗證](驗證.md) · [解析度測試結果](experiments/resolution_optimization/README.md) · [資料來源與使用範圍](SOURCES.md)

## 使用者校正與語意分析

[Booth 擴充模組](modules/user_review/)提供兩種模式。A 直接分析 Whisper 逐字稿與 emotion2vec 聲學情緒。B 讓說話者先修正文字、填寫感受或補充情境，再請語言模型判讀情緒、事件、原因與回覆策略。分析到策略為止，不產生最終回覆或影片。

請依[模組安裝與啟動說明](modules/user_review/README.md)部署至上游 EmpaAva_System。辨識與校正資料會送往指定的模型 API，測試前請確認資料可供該服務使用。

## 嘴形與下巴控制

EmpaAva G 是一個控制 **3D 虛擬人嘴形與下巴動作** 的 Python 模組。它根據英文語音與逐字稿調整嘴唇開合的時機和幅度。例如說 *back* 時，G 會讓雙唇在 /b/ 閉合，接著依母音 /æ/ 的時長和重音調整張口幅度。

G 在 FLAME 臉部動作合併後、渲染前執行。它讀取原始動作檔（B0），保留頭部旋轉與角色形狀，將修正後的動作另存為 NPZ 檔，交給原有渲染器使用。

## 渲染解析度與畫質

固定角色、攝影機與同一段 44 幀動作，測試 R100、R80、R60、R40 四種解析度。R60（330 × 482）的平均渲染時間為 **1.898 秒**，相較 R100（550 × 802）的 4.431 秒減少 **57.16%**。放大回 R100 尺寸後，平均 SSIM 為 **0.9830**，PSNR 為 **36.635 dB**。

渲染時間取五次平均，包含請求與 PNG 輸出。畫質使用第一次執行的 44 組對應影格計算。這個結果只涵蓋單一角色與動作的渲染流程，無法直接推估完整對話系統的加速幅度。詳見[實驗設定與結果](experiments/resolution_optimization/README.md)。

## 資料夾導覽

| 資料夾 | 內容與用途 |
| --- | --- |
| [`reproduction/`](reproduction/) | [data/](reproduction/data/) 的量測表與 [tools/](reproduction/tools/) 的離線驗證腳本，由 [reproduce.py](reproduce.py) 統一呼叫。 |
| [`experiments/lip_motion/`](experiments/lip_motion/SETUP.md) | 60 組測試清單、校準姿勢來源、配對動作生成與測試。 |
| [`experiments/evaluate_motion/`](experiments/evaluate_motion/README.md) | [scores/](experiments/evaluate_motion/scores/) 的匿名距離和開合誤差、逐片重算與自備原始影片的模型評估程式。 |
| [`empaava_g/`](empaava_g/) | 核心[控制流程](empaava_g/_pipeline.py)、[Python API](empaava_g/api.py) 與[命令列介面](empaava_g/__main__.py)。`correct_motion()` 處理動作陣列，`process()` 讀寫 NPZ 檔。 |
| [`empaava_g/assets/`](empaava_g/assets/) | `statistics.npz` 保存真人同音素的彙整曲線、控制方向與平滑權重，`settings.json` 保存控制參數。個別參考姿勢由使用者在本機提供。 |
| [`examples/`](examples/) | [empaava_hook.py](examples/empaava_hook.py) 示範兩個整合步驟。`after_tts` 準備共用語音，`after_merge` 在渲染前套用 G。 |
| [`tests/`](tests/) | [test_controller.py](tests/test_controller.py) 用合成訊號、姿勢和動作陣列測試轉檔、命令列、輸入檢查、輸出一致性與原檔保護。 |
| [`tools/`](tools/) | [prepare_poses.py](tools/prepare_poses.py) 從指定影格擷取參考姿勢，[check_module.py](tools/check_module.py) 檢查提交路徑，[prepare_case.py](tools/prepare_case.py) 依編號準備台詞、語音及 B0，[render_pair.py](tools/render_pair.py) 匯出兩版影片，[verify_archive.py](tools/verify_archive.py) 供備有原始封存資料的使用者逐幀核對動作。 |
| [`modules/`](modules/) | 獨立擴充模組，各自管理安裝方式及依賴。 |
| [`modules/_template/`](modules/_template/) | [模組說明範本](modules/_template/README.md)，供開發者填寫安裝方式、輸入輸出格式及測試步驟。 |
| [`modules/user_review/`](modules/user_review/) | 使用者校正模組。[安裝器](modules/user_review/install.py)依[檔案清單](modules/user_review/manifest.json)核對內容並備份既有程式。 |
| [`modules/user_review/payload/`](modules/user_review/payload/) | 按上游目錄結構排列的七個部署檔案。 |
| [`payload/apps/`](modules/user_review/payload/apps/) | [booth/](modules/user_review/payload/apps/booth/) 包含前端校正視窗、後端分析端點與相關支援程式。 |
| [`payload/scripts/`](modules/user_review/payload/scripts/) | 語意分析程式及 A、B 兩種模式的啟動腳本。 |
| [`.github/`](.github/) | [Pull Request 範本](.github/pull_request_template.md)，用來說明修改範圍、相容性與驗證結果。 |
| [`experiments/`](experiments/) | 獨立實驗的程式、設定說明與量測資料。 |
| [`experiments/resolution_optimization/`](experiments/resolution_optimization/) | 解析度實驗的測試條件、四組結果與重現方式。下列路徑相對於此目錄。 |
| [`scripts/`](experiments/resolution_optimization/scripts/) | `benchmark_resolution.py` 記錄渲染時間，`evaluate_quality.py` 比較對應影格的 SSIM 和 PSNR。 |
| [`results/`](experiments/resolution_optimization/results/) | 分為渲染效能和畫質兩類，共四份 CSV。 |
| [`results/rendering/`](experiments/resolution_optimization/results/rendering/) | [每次量測](experiments/resolution_optimization/results/rendering/metrics.csv)與[逐幀耗時](experiments/resolution_optimization/results/rendering/frame_times.csv)。 |
| [`results/quality/`](experiments/resolution_optimization/results/quality/) | [畫質摘要](experiments/resolution_optimization/results/quality/quality_summary.csv)與[逐幀畫質](experiments/resolution_optimization/results/quality/quality_per_frame.csv)。 |

根目錄的 [pyproject.toml](pyproject.toml) 和 [requirements.txt](requirements.txt) 僅適用於 G 套件。使用者校正模組需另外安裝。重跑解析度實驗需另備渲染服務及授權輸入，畫質分析另需 Pillow。提交變更前請閱讀[協作規定](CONTRIBUTING.md)。

## EmpaAva G 快速開始

### 安裝與合成測試

建議使用 Python 3.12 的獨立環境。在含有 `pyproject.toml` 的專案根目錄執行以下指令。測試會自行產生輸入，無須 GPU、角色模型或外部姿勢檔。

```bash
python -m pip install .
python -I -m empaava_g --version
python -I -m unittest discover -s tests -v
```

預期版本為 `empaava-g 1.0.0`，四項測試通過時會顯示 `OK`。合成測試驗證程式介面與輸出一致性，實際嘴形效果需搭配語音及動作資料評估。

### 用自己的語音與動作執行

| 輸入 | 要求 |
| --- | --- |
| `--wav` | 產生原始動作時使用的同一份 24 kHz、單聲道 PCM16 WAV。 |
| `--text-file` | UTF-8 英文逐字稿，依實際讀音展開數字與縮寫。 |
| `--motion` | 同一次生成、合併後的 25 fps FLAME 動作 NPZ，包含 `expr` 與 `jaw_pose`。 |
| `EMPAAVA_G_POSES` | 環境變數，指向本機的參考姿勢 NPZ。可用 `tools/prepare_poses.py` 從有權使用的參考動作建立。 |

先依[操作說明第 3 步](操作說明.md)準備姿勢檔並設定環境變數，再將下列路徑換成自己的檔案。參考姿勢的選擇會影響修正結果。

```bash
python -m empaava_g --wav speech_24k.wav --text-file spoken.txt --motion flame_motion_B0.npz --output flame_motion_G.npz
```

請指定新的輸出檔名。G 只修改前 50 維表情係數 `expr[:, :50]` 與下巴姿態 `jaw_pose`，不會覆寫原始動作。若要輸出影片，請將新動作檔與同一份語音交給渲染器。

## EmpaAva G 控制方法

1. **定位發音。** 使用 [PocketSphinx](empaava_g/_align.py) 對齊語音與英文逐字稿，找出每個音素的起訖時間。
2. **調整嘴形與銜接。** 依音素控制閉唇、圓唇與唇齒接觸，參考 [CREMA-D 的同音素統計曲線](empaava_g/_timing.py)調整嘴寬和張口幅度。[平滑相鄰影格](empaava_g/_smoothing.py)時保留必要的閉唇與停頓。
3. **調整母音張口幅度。** [母音補償](empaava_g/_accent.py)會估計限制最大張口時減少的幅度，再依母音種類、持續時間、音高和音量決定補回多少。
