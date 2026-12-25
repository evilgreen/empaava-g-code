"""Local Booth capture -> original perception pipeline -> reviewed text LLM reply."""
from __future__ import annotations

import hashlib
import io
import json
import os
import shlex
import subprocess
import threading
import urllib.error
import urllib.parse
import urllib.request
import uuid
import wave
from datetime import datetime, timezone
from pathlib import Path


SYSTEM_PROMPT = (
    "你是視訊對話中的友善助手。請以繁體中文，用二至四句話自然回應使用者。"
    "依據語音轉錄的實際內容，不要捏造背景。若提供使用者補充文字，"
    "請同時考慮其中的背景、需求與限制；若與轉錄內容矛盾，可簡短確認。"
    "語音情緒只是可能出錯的聲學分類，不能當作使用者內心感受的定論。"
)


class Optional2Error(Exception):
    def __init__(self, message, status=400):
        super().__init__(message)
        self.status = status


class Optional2Service:
    def __init__(self, root, settings_lock=None, ssl_context=None):
        self.root = Path(root).resolve()
        self.mode = os.environ.get("BOOTH_ANALYSIS_MODE", "corrected")
        if self.mode not in {"original", "corrected"}:
            raise ValueError("Invalid analysis mode")
        self.output = self.root / "runtime/outputs/booth_analysis" / self.mode
        self.settings_lock = settings_lock or threading.Lock()
        self.ssl_context = ssl_context
        self.capture_lock = threading.Lock()
        self.drafts_lock = threading.Lock()
        self.drafts = {}

    @property
    def enabled(self):
        return os.environ.get("BOOTH_OPTIONAL2", "0") == "1"

    def settings(self):
        with self.settings_lock:
            return {
                "apiKey": os.environ.get("OPENAI_API_KEY", "").strip(),
                "baseUrl": os.environ.get("OPENAI_BASE_URL", "https://openrouter.ai/api/v1").strip(),
                "model": os.environ.get("LLM_MODEL", "").strip(),
            }

    def handle(self, handler, path):
        try:
            if path == "/api/optional2/config" and handler.command == "GET":
                settings = self.settings()
                handler.send_json({"enabled": self.enabled, "hasApiKey": bool(settings["apiKey"]),
                                   "baseUrl": settings["baseUrl"], "model": settings["model"], "mode": self.mode})
                return
            if not self.enabled:
                raise Optional2Error("Optional 2 模式尚未啟用。", 404)
            if handler.command != "POST":
                raise Optional2Error("Not found", 404)
            self.check_origin(handler)
            owner = self.owner(handler)
            length = int(handler.headers.get("Content-Length", "0") or 0)
            limit = 64 * 1024 * 1024 if path.endswith("/transcribe") else 64 * 1024
            if not 0 < length <= limit:
                raise Optional2Error("請求過大或沒有內容；請將錄影限制在 90 秒內。", 413)
            if path == "/api/optional2/transcribe":
                if not handler.headers.get("Content-Type", "").startswith("multipart/form-data"):
                    raise Optional2Error("請使用影音上傳格式。")
                _fields, files = handler.read_multipart()
                result = self.transcribe(owner, files)
            elif path == "/api/optional2/reply":
                if handler.headers.get_content_type() != "application/json":
                    raise Optional2Error("請使用 JSON 格式。")
                body = handler.read_json()
                if body is None:
                    return
                if not isinstance(body, dict):
                    raise Optional2Error("JSON 必須是物件。")
                result = self.reply(owner, body)
            else:
                raise Optional2Error("Not found", 404)
            handler.send_json(result)
        except Optional2Error as exc:
            handler.send_json({"error": str(exc)}, exc.status)
        except (ValueError, TypeError) as exc:
            handler.send_json({"error": f"請求格式錯誤：{exc}"}, 400)
        except (BrokenPipeError, ConnectionResetError):
            return
        except Exception:
            handler.send_json({"error": "處理或保存結果失敗，請確認輸出目錄權限。"}, 500)

    @staticmethod
    def check_origin(handler):
        host = handler.headers.get("Host", "")
        port = handler.server.server_port
        if host not in {f"localhost:{port}", f"127.0.0.1:{port}"}:
            raise Optional2Error("僅允許本機操作。", 403)
        origin = handler.headers.get("Origin")
        if origin and origin != f"http://{host}":
            raise Optional2Error("請從同一個 Booth 網頁操作。", 403)

    @staticmethod
    def owner(handler):
        user = handler.current_user()
        if user:
            if user["status"] != "active":
                raise Optional2Error("Account disabled", 403)
            return "user:" + str(user["id"])
        guest_id = handler.headers.get("X-Guest-Id", "").strip()
        if not guest_id or len(guest_id) > 160:
            raise Optional2Error("請重新進入訪客對話。", 401)
        return "guest:" + guest_id

    @staticmethod
    def check_audio(audio):
        if not audio:
            raise Optional2Error("沒有錄到聲音，請開啟麥克風後重錄。")
        try:
            with wave.open(io.BytesIO(audio), "rb") as wav:
                if wav.getnchannels() not in (1, 2) or wav.getsampwidth() != 2:
                    raise Optional2Error("請使用網頁錄製的 PCM WAV。")
                duration = wav.getnframes() / wav.getframerate()
        except (wave.Error, EOFError, ZeroDivisionError):
            raise Optional2Error("錄音不是有效的 WAV 檔案。") from None
        if not 0.8 <= duration <= 90:
            raise Optional2Error("請錄製 1 至 90 秒的內容，再按 Stop。")
        return duration

    def command(self, run_dir):
        container = self.root / "runtime/containers/gaussianav_jammy"
        python = self.root / "runtime/cache/venvs/perception310/bin/python"
        whisper = self.root / "runtime/cache/xdg/whisper/small.pt"
        ser = self.root / "runtime/cache/modelscope/models/iic/emotion2vec_plus_seed"
        script_root = self.root / "integrations/perception"
        for path in (container, python, whisper, ser, script_root / "scripts/run_perception.py"):
            if not os.path.lexists(path):
                raise Optional2Error(f"找不到辨識環境或模型：{path}", 500)
        q = shlex.quote
        exports = {
            "HF_HOME": self.root / "runtime/cache/hf",
            "XDG_CACHE_HOME": self.root / "runtime/cache/xdg",
            "MODELSCOPE_CACHE": self.root / "runtime/cache/modelscope",
        }
        lines = ["set -e", 'export LD_LIBRARY_PATH="/usr/lib/wsl/lib:/usr/lib/x86_64-linux-gnu:/lib/x86_64-linux-gnu:${LD_LIBRARY_PATH:-}"']
        lines.extend(f"export {key}={q(str(value))}" for key, value in exports.items())
        lines.append('export PATH="/usr/bin:$PATH"')
        lines.append(f"cd {q(str(script_root))}")
        lines.append(" ".join(map(q, [str(python), "scripts/run_perception.py",
                      "--wav", str(run_dir / "input.wav"),
                      "--out_json", str(run_dir / "perception"),
                      "--model", str(whisper), "--language", "auto",
                      "--speaker_id", "user", "--ser_model", str(ser)])))
        command = ["apptainer", "exec", "--nv", "-B", f"{self.root}:{self.root}"]
        if Path("/usr/lib/wsl").exists():
            command += ["-B", "/usr/lib/wsl:/usr/lib/wsl"]
        return command + [str(container), "bash", "-c", "\n".join(lines)]

    def transcribe(self, owner, files):
        audio = (files.get("audio") or {}).get("data", b"")
        duration = self.check_audio(audio)
        if not self.capture_lock.acquire(blocking=False):
            raise Optional2Error("另一筆語音辨識仍在執行，請稍後重試。", 409)
        try:
            turn_id = uuid.uuid4().hex
            run_dir = self.output / turn_id
            run_dir.mkdir(parents=True, exist_ok=False)
            (run_dir / "input.wav").write_bytes(audio)
            video = files.get("video") or {}
            if video.get("data"):
                suffix = Path(video.get("filename", "input.webm")).suffix.lower()
                if suffix not in {".webm", ".mp4", ".mov", ".m4v"}:
                    suffix = ".webm"
                (run_dir / ("input_video" + suffix)).write_bytes(video["data"])
            log_path = run_dir / "perception.log"
            try:
                with log_path.open("w", encoding="utf-8") as log:
                    completed = subprocess.run(self.command(run_dir), stdout=log,
                                               stderr=subprocess.STDOUT, timeout=300, check=False)
            except subprocess.TimeoutExpired:
                raise Optional2Error(f"辨識超過五分鐘；錄音已保留。日誌：{log_path}", 504) from None
            except FileNotFoundError:
                raise Optional2Error("找不到 Apptainer，請從已安裝 Apptainer 的 Ubuntu 啟動。", 500) from None
            if completed.returncode != 0:
                raise Optional2Error(f"辨識失敗，錄音已保留。請查看：{log_path}", 500)
            result_path = run_dir / "perception/input_perception.json"
            if not result_path.is_file():
                raise Optional2Error(f"沒有產生本次辨識結果，請查看：{log_path}", 500)
            perception = json.loads(result_path.read_text(encoding="utf-8"))
            text = str(perception.get("text", "")).strip()
            if not text:
                raise Optional2Error("這次沒有辨識到文字，請確認麥克風後重錄。")
            draft = {"turnId": turn_id, "owner": owner, "runDir": str(run_dir),
                     "duration": duration, "createdAt": datetime.now(timezone.utc).isoformat(),
                     "perception": perception, "lock": threading.Lock(), "cache": {}}
            metadata = {key: value for key, value in draft.items() if key not in {"lock", "cache"}}
            (run_dir / "draft.json").write_text(json.dumps(metadata, ensure_ascii=False, indent=2), encoding="utf-8")
            with self.drafts_lock:
                self.drafts[turn_id] = draft
            return {"ok": True, "turnId": turn_id, "transcript": text,
                    "emotion": perception.get("emotion", "unknown"),
                    "emotionScore": perception.get("emotion_score"),
                    "duration": duration, "resultPath": str(result_path)}
        finally:
            self.capture_lock.release()


    def reply(self, owner, body):
        with self.drafts_lock:
            draft = self.drafts.get(str(body.get("turnId", "")))
        if not draft or draft["owner"] != owner:
            raise Optional2Error("找不到本次錄音，請重新錄製。", 404)
        settings = self.settings()
        if not settings["apiKey"] or not settings["model"]:
            raise Optional2Error("請先在啟動網站的終端機設定 OPENAI_API_KEY 與 LLM_MODEL。", 400)
        text = str(body.get("transcript", draft["perception"]["text"])).strip()
        note = str(body.get("extraDetail", "")).strip()
        emotion = str(body.get("intendedEmotion", "")).strip()
        if not text or len(text)>12000 or len(note)>4000 or len(emotion)>200:
            raise Optional2Error("輸入長度不符，請縮短文字。")
        if self.mode == "original":
            text, note, emotion = draft["perception"]["text"], "", ""
        correction = {"transcript":text,"extraDetail":note,"intendedEmotion":emotion}
        signature=hashlib.sha256(json.dumps([self.mode,settings["model"],settings["baseUrl"],correction],ensure_ascii=False).encode()).hexdigest()
        if not draft["lock"].acquire(blocking=False):
            raise Optional2Error("本次分析正在執行，請稍候。",409)
        try:
            if signature in draft["cache"]:
                return {**draft["cache"][signature],"cached":True}
            directory=Path(draft["runDir"])/("analysis_"+uuid.uuid4().hex[:12])
            directory.mkdir()
            (directory/"request.json").write_text(json.dumps({"mode":self.mode,"perception":draft["perception"],"correction":correction},ensure_ascii=False,indent=2),encoding="utf-8")
            env=os.environ.copy()
            for key in ("OPENAI_API_KEY","OPENAI_BASE_URL","LLM_MODEL"):
                env["APPTAINERENV_"+key]=env.get(key,"")
            cmd=["apptainer","exec","-B",f"{self.root}:{self.root}",str(self.root/"runtime/containers/gaussianav_jammy"),str(self.root/"runtime/cache/venvs/perception310/bin/python"),str(self.root/"scripts/booth_analysis_runner.py"),str(self.root),str(directory)]
            try:
                with (directory/"analysis.log").open("w",encoding="utf-8") as log:
                    process=subprocess.run(cmd,env=env,stdout=log,stderr=subprocess.STDOUT,timeout=180,check=False)
            except subprocess.TimeoutExpired:
                raise Optional2Error("LLM 分析逾時；請查看本次 analysis.log，未使用 fallback。",504) from None
            result_file=directory/"result.json"
            if not result_file.exists():
                raise Optional2Error(f"分析未完成，請查看 {directory / 'analysis.log'}",502)
            result=json.loads(result_file.read_text(encoding="utf-8"))
            if process.returncode or not result.get("ok"):
                raise Optional2Error(result.get("error","LLM 分析失敗；未使用 fallback。"),502)
            result.update(turnId=draft["turnId"],resultPath=str(directory),extraDetail=note,cached=False)
            draft["cache"][signature]=result
            return result
        finally:
            draft["lock"].release()
