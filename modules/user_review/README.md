# 兩個獨立的模擬視訊分析網站

先 Ctrl+C 停止舊 Booth / optional2_demo 服務，再從專案根目錄執行 install.py。
原版網站：bash scripts/start_booth_original_analysis.sh（7862）
改良網站：另一個 Ubuntu 終端機執行 bash scripts/start_booth_corrected_analysis.sh（7863）
兩個網站都使用同一個 LLM_MODEL。未設定 Key 時，各自終端機會隱藏詢問；不寫入檔案。

各自開啟網站並進入視訊房間，允許相機麥克風，按 Action 說話，再按 Stop。
A：辨識完成後直接呼叫原專案 build_task1_input 的分析函式。
B：辨識後先跳出校正視窗，確認後呼叫相同函式，並加入使用者校正優先規則。
兩個網站都會顯示說話者情緒、事件情境、情緒原因、回覆策略。
只分析文字與語音情緒；影像只保存，未接 AvaMERG；不產生數位人影片或最終對話回答。

輸出：runtime/outputs/booth_analysis/original 或 corrected / 本次ID。
錄音 input.wav、影片 input_video.webm、perception/ 辨識結果。
analysis_*/ 中保存 request.json、perception_input.json、messages.json、metadata.json、llm_raw_json.json、task1_input.json、result.json。
失敗不使用 fallback，顯示錯誤；不要將 429 當成分析結果。
原版拒絕採用從前端傳入的校正。B 保留原始聲學情緒，另外記錄使用者自述。
校正規則不保證模型一定遵守，請人工檢查結果。分別錄音時也要比較原始辨識文字。
兩個網站不可同時按 Stop（避免兩份 GPU 模型同時載入）；請依序測試。
重啟服務後需重新錄音；已保存結果仍存在。新增功能不寫入原專案 History。
安裝前會檢查已知檔案版本並備份；若有未知修改則停止。

## Integration and scope

This module is an installation patch for EmpaAva_System.
It requires the original project, runtime assets, Apptainer,
and the perception310 Python environment.

The app.js and server.py files include upstream Booth code.
Our contribution is the user-review interface, analysis integration,
correction-handling prompt rules, and two-mode launch scripts.
Retain upstream license notices and component terms.

From the EmpaAva_System project root, install with:

python3 ../empaava-g-code/modules/user_review/install.py

Launch the baseline:
bash scripts/start_booth_original_analysis.sh

Launch the reviewed version in another terminal:
bash scripts/start_booth_corrected_analysis.sh

Configure OPENAI_API_KEY, OPENAI_BASE_URL, and LLM_MODEL through
environment variables. Do not commit API keys.

This module performs transcription, acoustic emotion recognition,
and LLM semantic analysis. It does not perform AvaMERG inference
or generate a final avatar response.

Experimental results, screenshots, recordings, and the report
are maintained separately in the group's materials repository.
