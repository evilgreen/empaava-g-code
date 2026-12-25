# EmpaAva 語音辨識與情緒校正實驗

這個模組在 EmpaAva Booth 加入兩種語意分析流程，用來觀察使用者校正能否改善模型對說話者情緒、事件情境、情緒原因和回覆策略的判讀。

| 模式 | 本機網址 | 送入語意分析的資料 |
| --- | --- | --- |
| A 原始流程 | [localhost:7862](http://localhost:7862) | 直接採用 Whisper 逐字稿及 emotion2vec 的聲學情緒。 |
| B 校正流程 | [localhost:7863](http://localhost:7863) | 使用者確認或修訂逐字稿，可另填自述情緒與補充說明。系統保留原始辨識值，提示模型優先參考明確校正。 |

兩種模式都呼叫上游的 `build_task1_input.py`。分析到回覆策略為止，未執行 AvaMERG、產生最終對話回覆或渲染角色。相機畫面只保存在本機，未用於情緒辨識。

## 環境與安裝

這是安裝到 [EmpaAva_System](https://github.com/1114531938/EmpaAva_System/tree/19e2d7f2309e7d716d61a8d9d01a6d2d9a2da411) 的擴充模組。安裝器已對照該版本的 Booth 檔案。請在 Linux 上備妥 Python 3.10、Bash、Apptainer、可供容器使用的 NVIDIA GPU 及上游 Booth 必要資源。安裝器只部署程式，不會下載模型或建立環境。

辨識服務使用下列相對於 `EmpaAva_System/` 的路徑。請先確認實際環境可從容器內存取。

| 路徑 | 用途 |
| --- | --- |
| `runtime/containers/gaussianav_jammy` | Apptainer 容器 |
| `runtime/cache/venvs/perception310/bin/python` | 安裝上游辨識依賴及 OpenAI Python SDK 的直譯器。若上游只提供 `perception/`，須另備此路徑相容的環境。 |
| `runtime/cache/xdg/whisper/small.pt` | Whisper small 語音辨識模型 |
| `runtime/cache/modelscope/models/iic/emotion2vec_plus_seed` | emotion2vec 聲學情緒模型 |

先停止執行中的 Booth 服務。以下假設兩個專案放在同一層目錄，**從 EmpaAva_System 根目錄**執行。

```bash
python3 ../empaava-g-code/modules/user_review/install.py
```

[安裝器](install.py) 會依 [manifest.json](manifest.json) 核對 [payload/](payload/) 內的七個檔案。若目的檔有未識別的變動，安裝器會在寫入前停止。既有檔的備份位於 `runtime/backups/booth_two_sites/<時間戳>/`。建議在乾淨的上游副本安裝。

## 啟動及比較

在兩個終端機中，分別從 `EmpaAva_System/` 執行以下指令。兩邊使用相同的 `OPENAI_BASE_URL` 與 `LLM_MODEL`，預設為 OpenRouter 與 `nvidia/nemotron-3.5-lightning:free`。若預設模型無法使用，兩邊請指定同一個可用模型。各終端機若未設定 `OPENAI_API_KEY`，啟動腳本會隱藏輸入並提示提供金鑰。請使用與服務端點相符的金鑰，避免把金鑰寫入程式或提交到 Git。

```bash
# 終端機 A
bash scripts/start_booth_original_analysis.sh
```

```bash
# 終端機 B
bash scripts/start_booth_corrected_analysis.sh
```

1. 開啟本機網址，進入視訊房間並授予麥克風及相機權限。按 **Action** 說話，錄製 1 至 90 秒後按 **Stop**。兩邊請依序操作以避免同時載入兩套 GPU 模型。
2. A 在辨識後直接分析。B 會先呈現校正視窗，確認後才送出。檢查兩邊的四個分析欄位及原始逐字稿。分次錄音可能造成辨識差異，使用者補充也不保證模型一定遵從。
3. 分析失敗時畫面會顯示錯誤，沒有替代答案。請排除 API 限流等失敗紀錄。重啟服務後需重新錄製，舊檔仍留在本機。

## 資料流與保存

- **本機資料。** `runtime/outputs/booth_analysis/<original 或 corrected>/<本次 ID>/` 保存錄音、上傳的影片、辨識結果及 `analysis_*/` 中的輸入、提示、模型輸出與執行紀錄。請使用已取得同意的測試資料，妥善清理並避免上傳。
- **模型服務。** [語意分析程式](payload/scripts/booth_analysis_runner.py) 將辨識 JSON 作為提示的一部分傳至設定的 API，內容可包含逐字稿、聲學情緒、檔案路徑及其他中繼資料。B 也會提供原始辨識文字和使用者校正。此呼叫不傳送原始音訊或影片。請勿在錄音或補充欄位中提供敏感資訊。

## 程式來源

`payload/apps/booth/app.js` 與 `server.py` 改自 EmpaAva_System 的 Booth 前後端，保留上游 [Apache 2.0 授權](LICENSE) 與 [NOTICE](NOTICE)。本組加入校正介面、分析端點、校正提示規則及雙模式啟動腳本。容器、模型與角色素材依[上游第三方條款](https://github.com/1114531938/EmpaAva_System/blob/19e2d7f2309e7d716d61a8d9d01a6d2d9a2da411/THIRD_PARTY_LICENSES.md)另行取得。
