# Exp_56 嘴形與下巴控制

本實驗固定英文回覆、語音、角色與原始動作。B0 使用未修正的 FLAME 合併動作，G 在同一份動作上調整前 50 維表情及 3 維下巴。以下指令從程式庫根目錄執行，`python` 指向已安裝本專案的 Python 3.12 環境。安裝方式見[操作說明](../../操作說明.md)。若只想核對表格，請直接依[重現指南](../../REPRODUCE.md)操作，無需準備姿勢或 GPU。

## 1. 選擇重跑方式

| 手邊的資料 | 可以驗證的內容 |
|---|---|
| 只有公開程式及其 Python 依賴 | 執行下方測試，檢查配對清單、輸出欄位及合成輸入下的 B0/G 流程。 |
| 已獲授權的 AvaMERG-test、上游模型、角色和自備校準姿勢 | 按第 2、3 節生成同一批台詞的新 B0/G 動作。產生影片另需上游渲染環境。 |
| 已獲授權的原始開發資料與 Exp_56 封存 | 按第 2、4 節逐幀核對當時的 G。此驗證只用 CPU，不涉及重新渲染。 |

```bash
python -m unittest discover -s experiments/lip_motion -p test_replay.py -v
```

[cases.csv](cases.csv) 列出 60 組實驗 ID（`no`，1501–1560）。`item` 是 30 句中的序號，`source` 對應 AvaMERG-test 的 `conversation_id`。取 `turns[0].response` 去除兩端空白，以 UTF-8 計算 `text_sha256`。`clip_id` 是本地檔名，`first` 是原實驗先渲染的版本。B0 和 G 各先執行 30 次。表內保留共同的語氣提示 `prompt`、原始 24 kHz WAV 的 SHA-256 及有效影格數，沒有逐字稿或錄音。

第 1–20 句只有角色 306（音色 6224）。第 21–30 句另加 2001（1801）、2002（3553）與 2003（6346）。範例 1545 是第 27 句的 306 版本，對應報告圖 5。

## 2. 指定一份本機校準檔

**自備姿勢。** 用有權使用、與 B0 同座標系且獨立於評估句子的參考動作及影片。先確認原片從第 0 幀開始、25 fps、未剪輯或改速。若第一幀是時間 0，1.20 秒對應第 30 幀。逐幀檢查後，將下列範例數字換成自己片中的幀號。

```bash
python tools/prepare_poses.py --motion private/reference.npz \
  --closed 10 --near 19 --relax 24 --rest 1 --round 32 \
  --round-bank 30 34 --teeth 42 44 --output private/poses.npz
export EMPAAVA_G_POSES="$PWD/private/poses.npz"
```

| 參數 | 選幀依據 |
|---|---|
| `--closed`、`--near` | 雙唇輕合，以及上下齒接近但雙唇微開。 |
| `--relax`、`--rest` | 語尾放鬆與平靜休息。避免瞪眼、咧嘴或誇張張口。 |
| `--round`、`--round-bank` | 一幀自然圓唇，另兩幀依序選接近 OW 和 UW 的口型。 |
| `--teeth` | 兩幀自然收齒、嘴唇微開的姿勢。 |

自選姿勢會改變閉唇時的間距、圓唇形狀與放鬆時的表情，進而影響後續的影片與指標。即使文字和語音完全相同，數值仍可能與報告不同。請固定同一套姿勢用於所有測試，並記錄來源與幀號。

**原實驗姿勢。** 已有授權的原始校準檔，可直接設定 `EMPAAVA_G_POSES`。若保有下列開發封存，也可以從同一組來源重新產生七個欄位。這些開發輸入及個別姿勢不隨公開版或課程 ZIP 散布。

```bash
python experiments/lip_motion/restore_poses.py --root /path/to/archive --output private/original.npz
export EMPAAVA_G_POSES="$PWD/private/original.npz"
```

`--root` 為以下四個目錄的共同上層。[restore_poses.py](restore_poses.py) 包含完整幀號、權重和 SHA-256 檢查。任一來源不符時會停止寫檔。

- `Exp_1/runs/<clip_id>/B0/deeptalk.npy` 提供五支開發片。closed 使用單幀，near、relax、round 使用多幀加權平均。
- `Exp_23/cal/probe6.bin` 提供每筆 53 維的圓唇試算姿勢，用兩對加權組合重建 round_bank。
- `Exp_29/analysis/drives.npz` 取兩個指定動作的第 69 和 64 幀形成 teeth。
- `Exp_43/analysis/observations.npz` 去掉前 309 幀的校準探測資料，依唇縫、嘴寬、嘴角和眼部狀態排序，對最接近放鬆狀態的 16 幀取平均形成 rest。

Windows PowerShell 將 `export` 那行改成 `$env:EMPAAVA_G_POSES = (Resolve-Path -LiteralPath 'private/poses.npz').Path`，檔名按實際選擇調整。每次更換姿勢檔請重啟 Python 程序。

## 3. 用同一批台詞生成新配對

依[上游環境設定](../../UPSTREAM.md)與[重現指南](../../REPRODUCE.md)執行 [prepare_case.py](../../tools/prepare_case.py) 的 text、voice、motion 三階段。也可按相同目錄結構準備授權輸入。以下假設前一步使用 `--inputs work/inputs`。

```text
work/inputs/dia91545utt1_6224/
  spoken.txt         UTF-8 英文台詞，必須符合該組文字雜湊
  speech.wav         實際驅動 DEEPTalk 的 24 kHz 單聲道 PCM16 音檔
  flame_motion.npz   與角色模板合併後、尚未套用 G 的 25 fps 動作
```

```bash
python experiments/lip_motion/replay.py --inputs work/inputs --case 1545 --output work/pair1545
```

全部 60 組需先準備完整輸入。請使用新的輸出目錄。

```bash
python experiments/lip_motion/replay.py --inputs work/inputs --all --output work/pairs60
```

每組輸出包含 `<clip_id>/B0/flame_motion.npz`、`<clip_id>/G/flame_motion.npz` 和一份共用 `speech.wav`。輸出目錄內的 `pairs.csv` 記錄影格數與原 WAV 的雜湊是否相符。新合成的語音可能受環境影響而不同，請檢查 `audio_matches_archive`。一般輸入模式不讀取歷史 G，`peak_error_vs_archive` 保持空白。將整個輸出目錄傳給 [render_pair.py](../../tools/render_pair.py) 的 `--pairs`，沿用相同的 `--case 1545` 或 `--all`。若要測試清單外的句子，請用[通用命令列](../../操作說明.md)。

## 4. 原始動作回歸驗證

這個模式需要本機原始 Exp_56 封存。指定 `--archive` 為 Exp_56 本身，目錄須包含 `protocol.json`、`voices/`、`inputs/` 及唯一的一份 `gpu_results/release-*/runs/`。每組需有 `raw/` 的 DEEPTalk NPY 和合併 NPZ、B0 與 G 的 NPZ 和 manifest。使用上節的原始校準姿勢。

```bash
python experiments/lip_motion/replay.py --archive /path/to/Exp_56 --all
```

不指定 `--output` 時只驗證，若需保留配對則另加新目錄。可改用 `--case 1545` 只驗一組。程式會重做 16 至 24 kHz 重採樣、核對音訊與原始動作雜湊、確認 B0 未改、重新對齊並計算 G。逐幀比較 G 的表情和下巴時容許最大絕對差 0.000002，其他欄位與第 51 維之後的表情必須完全相同。

**本組實測**　在 Windows x64、Python 3.12、[指定依賴版本](../../requirements.txt) 下，由開發封存重建七個姿勢欄位後執行公開版程式。60 組 WAV 均吻合，全部 7,024 個動作幀的 G 表情及下巴最大絕對差為 0。扣除 DEEPTalk 尾端補幀，實際影片共 6,905 幀。四組觸發 PocketSphinx 的重新對齊機制，使用相同音素串重新解碼後也通過逐幀核對。

另以範例 1545 從原始資料集提取文字，搭配封存的 WAV 與合併動作測試第 3 節的讀寫流程。B0 與 G 各 132 幀，所有陣列均與封存相同。本次測試涵蓋動作控制與檔案讀寫，未重新執行 EmotiVoice、DEEPTalk 或 GPU 影片渲染。
