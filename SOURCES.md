# 資料來源與使用範圍

本專案提供使用者校正模組、嘴形與下巴控制程式和統計量，以及渲染解析度實驗的程式與量測資料。使用者自行準備取得授權的輸入。請勿提交人物影像、錄音、逐字稿、個別姿勢或服務金鑰。

## 使用者校正模組

[Booth 擴充模組](modules/user_review/)的 `app.js` 與 `server.py` 改自 [EmpaAva_System 的 Booth](https://github.com/1114531938/EmpaAva_System/tree/19e2d7f2309e7d716d61a8d9d01a6d2d9a2da411/apps/booth)。模組目錄保留上游的 [Apache 2.0 授權](modules/user_review/LICENSE)與 [NOTICE](modules/user_review/NOTICE)。

辨識結果、校正內容與相關中繼資料會傳給指定的語言模型服務。原始錄音與影片保存在本機。使用前請取得參與者同意，了解所選服務的資料處理方式，並參閱[資料流與保存說明](modules/user_review/README.md#資料流與保存)。

## 渲染解析度量測

[四份 CSV](experiments/resolution_optimization/results/)記錄四種渲染尺寸的執行時間，以及R80、R60、R40 相對原尺寸 R100 的逐幀畫質。資料由[量測程式](experiments/resolution_optimization/scripts/)產生。重跑需自行準備合法取得的角色、相機與動作檔，詳見[實驗設定](experiments/resolution_optimization/README.md)。

## 統計量

- 同音素的時間曲線使用 [CREMA-D](https://github.com/CheyneyComputerScience/CREMA-D) 的中性語句。取 24 位說話者的測量結果，按每人自身活動範圍正規化。依音素在 11 個時間點取樣，先在每人內取平均，再跨人取中位數。公開檔案只含集合層級的曲線，未收錄個人影片、音訊或逐人軌跡。
- Contains information from [CREMA-D](https://github.com/CheyneyComputerScience/CREMA-D), made available under the [Open Database License 1.0](https://opendatacommons.org/licenses/odbl/1-0/). Individual database contents are covered by the [Database Contents License 1.0](https://opendatacommons.org/licenses/dbcl/1-0/). The aggregated phoneme table is provided in machine-readable form under ODbL 1.0 as the `median_*` arrays and `phase` in [statistics.npz](empaava_g/assets/statistics.npz).
- 其餘數值為研究過程估計的控制方向、投影係數、平滑權重和規則設定。執行用的七個姿勢欄位與原始校準檔均不隨本庫散布。

## 上游系統

整合範例依據 [EmpaAva System](https://github.com/1114531938/EmpaAva_System) 的介面。請參閱上游的[第三方授權與素材條款](https://github.com/1114531938/EmpaAva_System/blob/main/THIRD_PARTY_LICENSES.md)及[使用規範](https://github.com/1114531938/EmpaAva_System/blob/main/RESPONSIBLE_USE.md)。本庫不附模型權重、FLAME 模型檔、角色素材、渲染成果或聲音。相關資源的權利與取得條件仍由各上游規範決定。

- [FLAME](https://flame.is.tue.mpg.de/) — Li et al., *Learning a model of facial shape and expression from 4D scans*, ACM Transactions on Graphics, 2017.
- [DEEPTalk](https://github.com/1114531938/EmpaAva_System/tree/main/integrations/deeptalk) 提供上游語音動作生成。公開測試以合成陣列取代上游輸入。
- [PocketSphinx](https://github.com/cmusphinx/pocketsphinx) 用於英文逐字稿與語音時間對齊。依賴版本見 [requirements.txt](requirements.txt)。

## 公開重算資料

[測試清單](experiments/lip_motion/cases.csv) 僅以來源 ID、角色、音色、配對順序及檔案指紋標記樣本。英文回覆由讀者從 [AvaMERG 的 test.json](https://huggingface.co/datasets/ZhangHanXD/AvaMERG/tree/main) 在本機取得。合成提示為本組設定。校準姿勢重建工具只列來源、索引和計算方式。

[量測表](reproduction/data/)與[匿名視窗資料](experiments/evaluate_motion/scores/)包含本組實驗的數值及對四個案例的摘要。視窗值已移除時序，僅保留影音距離和跨參考講者的平均絕對誤差。沒有原始特徵向量、真人軌跡或受試者逐字稿。音素誤差的參考來自 [CREMA-D](https://github.com/CheyneyComputerScience/CREMA-D)，資料庫出處和條款見上方「統計量」。模型及版本出處見[評估指南](experiments/evaluate_motion/README.md)和[上游環境](UPSTREAM.md)。
