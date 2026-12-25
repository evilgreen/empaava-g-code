// Optional 2 controller. All recording and camera functions come from the original Booth.
export function createOptional2(hooks) {
  const state = {
    enabled: false, loaded: null, config: {}, phase: "idle", turn: null,
    transcript: "", extraDetail: "", reply: "", analysis: null, resultPath: "", intendedEmotion: "", error: "", pending: null,
    controller: null, epoch: 0, dialog: null, closeDialog: null,
  };
  const esc = value => String(value ?? "").replace(/[&<>"']/g, c => ({
    "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;",
  }[c]));
  const busy = () => ["starting", "transcribing", "replying"].includes(state.phase);
  const render = () => { if (hooks.inRoom()) hooks.render(); };

  async function load() {
    if (!state.loaded) {
      state.loaded = hooks.api("/api/optional2/config").then(config => {
        state.config = config;
        state.enabled = Boolean(config.enabled);
        if (state.enabled) hooks.setStopped(true);
      }).catch(error => {
        state.loaded = null;
        throw new Error("無法讀取 Booth 模式設定。請先重啟修改後的伺服器，再重新整理網頁：" + (error.message || error));
      });
    }
    return state.loaded;
  }

  function abort() {
    state.epoch += 1;
    state.controller?.abort();
    state.controller = null;
    state.closeDialog?.(null);
    state.closeDialog = null;
    if (state.phase !== "done") state.phase = state.turn ? "review" : "idle";
  }

  function reset() {
    abort();
    Object.assign(state, {phase: "idle", turn: null, transcript: "", extraDetail: "",
                          reply: "", analysis: null, resultPath: "", intendedEmotion: "", error: "", pending: null});
  }

  async function start() {
    if (!state.enabled || busy()) return;
    if (state.turn && !state.reply && !window.confirm("開始新錄音會離開目前尚未送出的內容。要繼續嗎？")) return;
    reset();
    const epoch = state.epoch;
    state.phase = "starting";
    hooks.setStopped(true);
    hooks.stopAuto();
    hooks.setReply("");
    render();
    try {
      await hooks.ensureCamera();
      if (epoch !== state.epoch) return;
      await hooks.startRecording();
      if (epoch !== state.epoch) {
        await hooks.stopRecording();
        return;
      }
      state.phase = "recording";
      hooks.setStopped(false);
      render();
    } catch (error) {
      if (epoch !== state.epoch) return;
      hooks.setStopped(true);
      state.phase = "error";
      state.error = error.message || String(error);
      render();
    }
  }

  async function finish() {
    if (!state.enabled || busy() || state.phase !== "recording") return;
    const epoch = state.epoch;
    state.phase = "transcribing";
    hooks.setStopped(true);
    hooks.stopAuto();
    render();
    try {
      await hooks.stopRecording();
      if (epoch !== state.epoch) return;
      const audio = hooks.audio();
      if (!audio || hooks.audioSeconds() < 0.8) throw new Error("錄音太短，請說話至少一秒，再按 Stop。");
      state.pending = {audio, video: hooks.video()};
      await transcribe(epoch);
    } catch (error) {
      fail(error, epoch);
    }
  }

  function fail(error, epoch) {
    if (epoch !== state.epoch) return;
    state.controller = null;
    state.phase = "error";
    state.error = error.name === "AbortError" ? "已取消。" : error.message || String(error);
    hooks.setStopped(true);
    render();
  }

  async function transcribe(epoch) {
    if (!state.pending) return;
    state.phase = "transcribing";
    state.error = "";
    render();
    const form = new FormData();
    form.append("audio", state.pending.audio, "input.wav");
    if (state.pending.video?.size) form.append("video", state.pending.video, "input_video.webm");
    state.controller = new AbortController();
    try {
      const result = await hooks.api("/api/optional2/transcribe", {
        method: "POST", body: form, signal: state.controller.signal,
      });
      if (epoch !== state.epoch || !hooks.inRoom()) return;
      state.controller = null;
      state.turn = result;
      state.transcript = result.transcript;
      state.phase = "review";
      render();
      if (state.config.mode === "original") await sendAnalysis({transcript: state.transcript, extraDetail: "", intendedEmotion: ""});
      else await review();
    } catch (error) {
      fail(error, epoch);
    }
  }

  async function retry() {
    if (busy() || !state.pending || state.turn) return;
    await transcribe(state.epoch);
  }

  function makeDialog() {
    state.closeDialog?.(null);
    const dialog = document.createElement("dialog");
    dialog.id = "optional2Dialog";
    dialog.style.cssText = "width:min(640px,92vw);max-height:88vh;overflow:auto;background:#13202a;color:#eef4f8;border:1px solid #52616e;border-radius:14px;padding:24px;z-index:10000;";
    dialog.innerHTML = `
      <form method="dialog" style="display:grid;gap:12px;">
        <h2 style="margin:0;">校正這次的語音輸入</h2>
        <label>辨識文字（可修正錯字）
          <textarea id="o2Transcript" maxlength="12000" style="display:block;box-sizing:border-box;width:100%;min-height:85px;margin-top:6px;">${esc(state.transcript)}</textarea>
        </label>
        <p style="margin:0;font-size:13px;">聲學情緒：${esc(state.turn.emotion)}；模型分數：${esc(state.turn.emotionScore ?? "未提供")}（不是正確率）</p>
        <label>想補充的背景、需求或限制（可留空）
          <textarea id="o2Detail" maxlength="4000" placeholder="例如：我只剩十分鐘，希望先完成能展示的部分。" style="display:block;box-sizing:border-box;width:100%;min-height:85px;margin-top:6px;">${esc(state.extraDetail)}</textarea>
        </label>
        <label>你想表達的情緒（可留空）<input id="o2Emotion" maxlength="200" value="${esc(state.intendedEmotion)}" style="display:block;width:100%;box-sizing:border-box;"></label>
        <p>確認後只送出文字與情緒資料供 LLM 分析；不傳送原始影音。使用伺服器預先設定的同一個模型。</p>
        <p id="o2DialogError" role="alert" style="margin:0;color:#ffb5ae;"></p>
        <div style="display:flex;gap:10px;flex-wrap:wrap;">
          <button type="button" data-o2-choice="detail">確認並分析</button>
          <button type="button" data-o2-choice="skip">不補充，直接送出</button>
          <button type="button" data-o2-choice="cancel">取消</button>
        </div>
      </form>`;
    document.body.appendChild(dialog);
    state.dialog = dialog;
    return new Promise(resolve => {
      let finished = false;
      const close = result => {
        if (finished) return;
        finished = true;
        state.transcript = dialog.querySelector("#o2Transcript").value.trim();
        state.extraDetail = dialog.querySelector("#o2Detail").value.trim();
        state.intendedEmotion = dialog.querySelector("#o2Emotion").value.trim();
        dialog.close();
        dialog.remove();
        if (state.dialog === dialog) state.dialog = null;
        if (state.closeDialog === close) state.closeDialog = null;
        resolve(result);
      };
      state.closeDialog = close;
      dialog.addEventListener("cancel", event => { event.preventDefault(); close(null); });
      dialog.addEventListener("close", () => close(null));
      dialog.querySelector("form").addEventListener("submit", event => event.preventDefault());
      dialog.querySelectorAll("[data-o2-choice]").forEach(button => button.addEventListener("click", () => {
        const choice = button.dataset.o2Choice;
        if (choice === "cancel") { close(null); return; }
        const transcript = dialog.querySelector("#o2Transcript").value.trim();
        const extraDetail = choice === "skip" ? "" : dialog.querySelector("#o2Detail").value.trim();
        if (!transcript) { dialog.querySelector("#o2DialogError").textContent="辨識文字不可空白。"; return; }
        close({transcript, extraDetail, intendedEmotion: choice === "skip" ? "" : dialog.querySelector("#o2Emotion").value.trim()});
      }));
      dialog.showModal();
      dialog.querySelector("#o2Detail").focus();
    });
  }

  async function review() {
    if (!state.turn || busy() || state.dialog) return;
    const epoch = state.epoch;
    state.phase = "review";
    state.error = "";
    const choice = await makeDialog();
    if (epoch !== state.epoch || !hooks.inRoom()) return;
    render();
    if (!choice) return;
    state.transcript = choice.transcript;
    state.extraDetail = choice.extraDetail;
    state.intendedEmotion = choice.intendedEmotion;
    await sendAnalysis(choice);
  }

  async function sendAnalysis(choice) {
    const epoch = state.epoch;
    state.phase = "replying";
    render();
    state.controller = new AbortController();
    try {
      const body = {turnId: state.turn.turnId, ...choice};
      const result = await hooks.api("/api/optional2/reply", {
        method: "POST", body: JSON.stringify(body), signal: state.controller.signal,
      });
      if (epoch !== state.epoch || !hooks.inRoom()) return;
      state.controller = null;
      state.analysis = result.analysis;
      state.resultPath = result.resultPath;
      state.reply = JSON.stringify(result.analysis);
      state.phase = "done";
      hooks.setReply("LLM 語意分析完成，請查看上方分析結果。");
      render();
    } catch (error) {
      fail(error, epoch);
    }
  }

  function renderPanel() {
    if (!state.enabled) return "";
    const status = {idle: "按 Action 開始，按 Stop 辨識", starting: "正在開啟錄製……",
      recording: "錄製中：說完請按 Stop（最長 90 秒）", transcribing: "正在上傳並辨識本次錄音，請稍候……",
      review: "已辨識，等待你確認補充內容", replying: "正在進行 LLM 語意分析……",
      done: "分析完成；可按 Action 錄製下一段", error: "本次處理未完成"}[state.phase];
    return `<section id="optional2Panel" style="position:absolute;top:48px;left:16px;right:16px;z-index:12;max-height:65%;overflow:auto;background:rgba(12,22,30,.94);border:1px solid #586978;border-radius:10px;padding:12px;color:#eef4f8;text-align:left;">
      <strong>${state.config.mode === "original" ? "A 原版：直接分析" : "B 改良版：補充後分析"}</strong><p style="font-size:12px">模型：${esc(state.config.model)}</p>
      <p style="margin:6px 0;font-size:13px;" aria-live="polite">${esc(status)}</p>
      <p id="optional2Transcript" style="margin:8px 0;white-space:pre-wrap;overflow-wrap:anywhere;">${esc(state.transcript || "尚未辨識本次錄音")}</p>
      ${state.turn ? `<p style="margin:4px 0;font-size:12px;">聲學情緒：${esc(state.turn.emotion)}；分數 ${esc(state.turn.emotionScore ?? "未提供")}（非正確率）</p>` : ""}
      ${state.extraDetail ? `<p style="margin:4px 0;font-size:13px;white-space:pre-wrap;">補充：${esc(state.extraDetail)}</p>` : ""}
      ${state.analysis ? `<dl>${Object.entries({speaker_emotion:"說話者情緒",event_scenario:"事件情境",emotion_cause:"情緒原因",goal_to_response:"回覆策略"}).map(([key,label])=>`<dt style="font-weight:bold;margin-top:8px">${label}</dt><dd style="margin:3px 0;white-space:pre-wrap">${esc(state.analysis[key])}</dd>`).join("")}</dl><p style="font-size:12px;overflow-wrap:anywhere">結果保存：${esc(state.resultPath)}（未使用 fallback）</p>` : ""}
      ${state.error ? `<p role="alert" style="color:#ffb5ae;white-space:pre-wrap;overflow-wrap:anywhere;">${esc(state.error)}</p>` : ""}
      ${state.turn ? `<button type="button" data-o2-review ${busy() ? "disabled" : ""}>${state.config.mode === "original" ? "重試分析" : "補充或修正後再分析"}</button>` : ""}
      ${state.pending && !state.turn && state.phase === "error" ? '<button type="button" data-o2-retry>重試本次辨識</button>' : ""}
    </section>`;
  }

  function bindPanel() {
    document.querySelector("#optional2Panel [data-o2-review]")?.addEventListener("click", () => state.config.mode === "original" ? sendAnalysis({transcript:state.turn.transcript}) : review());
    document.querySelector("#optional2Panel [data-o2-retry]")?.addEventListener("click", retry);
    const button = document.querySelector("[data-action='toggle-call-state']");
    if (state.enabled && button) {
      button.disabled = busy();
      button.title = state.phase === "recording" ? "停止錄製並辨識本次語音" : "開始錄製（手動 Stop）";
    }
  }

  return {
    get enabled() { return state.enabled; },
    load, abort, reset, start, finish, review, renderPanel, bindPanel,
    async toggle() { if (busy()) return; return state.phase === "recording" ? finish() : start(); },
  };
}
